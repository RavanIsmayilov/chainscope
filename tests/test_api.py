from fastapi.testclient import TestClient
from typer.testing import CliRunner

from chainscope.cli.main import app as cli
from chainscope.cli.seed import BRIDGE, COLLECTOR, EXCHANGE_DEPOSIT, FAILING_BOT, LOOP, THIEF
from tests.conftest import NETWORK, sign_in

ETHER = 10**18


def graph(client: TestClient, headers: dict[str, str], address: str, **options: object) -> dict:
    response = client.post(
        f"/api/v1/addresses/{NETWORK}/{address}/graph",
        headers=headers,
        json={"network_id": NETWORK, "address": address, **options},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_seed_runs_once(client: TestClient) -> None:
    result = CliRunner().invoke(cli, ["seed-dev-data", "--yes"])
    assert "already there" in result.output


def test_collector_score_comes_from_the_rules(
    client: TestClient, analyst: dict[str, str]
) -> None:
    profile = client.get(f"/api/v1/addresses/{NETWORK}/{COLLECTOR}", headers=analyst).json()
    assert profile["current_risk_level"] == "high"

    rules = {r["id"]: r["category"] for r in client.get("/api/v1/risk/rules", headers=analyst).json()}
    findings = client.get(f"/api/v1/risk/findings/{NETWORK}/{COLLECTOR}", headers=analyst).json()
    evidence = {rules[f["rule_id"]]: f["evidence"] for f in findings}
    assert set(evidence) == {
        "watchlist_funds_received",
        "circular_transfer_pattern",
        "rapid_fund_movement",
        "fan_in_pattern",
        "large_native_transfer",
    }
    assert evidence["circular_transfer_pattern"]["path"] == [COLLECTOR, *LOOP]
    assert evidence["watchlist_funds_received"]["watchlisted_senders"] == [THIEF]


def test_graph_describes_nodes_and_lists_each_edge_once(
    client: TestClient, analyst: dict[str, str]
) -> None:
    data = graph(client, analyst, COLLECTOR, depth=2)
    nodes = {n["address"]: n for n in data["nodes"]}
    assert nodes[THIEF]["labels"] == ["Bridge exploiter"]
    assert nodes[COLLECTOR]["risk_level"] == "high"

    edges = [(e["source"], e["target"], e["asset_key"]) for e in data["edges"]]
    assert len(edges) == len(set(edges))
    deposit = next(
        e
        for e in data["edges"]
        if (e["source"], e["target"], e["asset_key"]) == (COLLECTOR, EXCHANGE_DEPOSIT, "native")
    )
    assert deposit["total_value"] == str(455 * ETHER)
    assert deposit["transaction_count"] == 2


def test_failed_transactions_move_nothing(client: TestClient, analyst: dict[str, str]) -> None:
    assert graph(client, analyst, FAILING_BOT, depth=1)["edges"] == []

    profile = client.get(f"/api/v1/addresses/{NETWORK}/{FAILING_BOT}", headers=analyst).json()
    assert (profile["failed_tx_count"], profile["native_sent"]) == (7, "0")
    findings = client.get(f"/api/v1/risk/findings/{NETWORK}/{BRIDGE}", headers=analyst).json()
    assert len(findings) == 1  # the large transfer to the thief, not the failed calls


def test_invalid_address_is_a_client_error(client: TestClient, analyst: dict[str, str]) -> None:
    response = client.get(f"/api/v1/addresses/{NETWORK}/0x12", headers=analyst)
    assert response.status_code == 422


def test_search_finds_a_label_by_name(client: TestClient, analyst: dict[str, str]) -> None:
    result = client.get("/api/v1/search", params={"q": "exploiter"}, headers=analyst).json()
    assert result["labels"] == [{"label": "Bridge exploiter", "address": THIEF}]


def test_investigation_keeps_its_addresses(client: TestClient, analyst: dict[str, str]) -> None:
    created = client.post(
        "/api/v1/investigations",
        headers=analyst,
        json={"title": "Case", "related_addresses": [COLLECTOR.upper().replace("0X", "0x")]},
    ).json()
    assert created["related_addresses"] == [COLLECTOR]


def test_alert_history_stays_in_its_workspace(client: TestClient, analyst: dict[str, str]) -> None:
    alert = client.get("/api/v1/alerts", headers=analyst).json()["items"][0]
    url = f"/api/v1/alerts/{alert['id']}/transitions"
    moved = client.post(url, headers=analyst, json={"to_state": "acknowledged"})
    assert moved.json()["state"] == "acknowledged"
    assert len(client.get(url, headers=analyst).json()) == 1

    account = {"email": "other@example.com", "password": "another-password"}
    client.post("/api/v1/auth/register", json={**account, "display_name": "Other"})
    other = sign_in(client, account["email"], account["password"])
    workspace = client.post("/api/v1/workspaces", headers=other, json={"name": "Other"}).json()
    other["X-Workspace-Id"] = workspace["id"]
    assert client.get(url, headers=other).status_code == 404
