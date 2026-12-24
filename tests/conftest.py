"""The tests need an empty PostgreSQL database in CHAINSCOPE_TEST_DATABASE_URL."""

import os
from collections.abc import Iterator

import pytest

os.environ["CHAINSCOPE_DATABASE_URL"] = os.environ.get(
    "CHAINSCOPE_TEST_DATABASE_URL",
    "postgresql+asyncpg://chainscope:chainscope@localhost:5432/chainscope_test",
)
os.environ["CHAINSCOPE_TRUSTED_HOSTS"] = "testserver"

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from chainscope.api.app import app
from chainscope.cli.main import app as cli
from chainscope.cli.seed import DEMO_EMAIL, DEMO_PASSWORD
from chainscope.security.rate_limit import auth_rate_limiter

NETWORK = "local-devnet"


@pytest.fixture(scope="session")
def database() -> None:
    config = Config("alembic.ini")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    result = CliRunner().invoke(cli, ["seed-dev-data", "--yes"])
    assert result.exit_code == 0, result.output


@pytest.fixture(scope="session")
def client(database: None) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def sign_in(client: TestClient, email: str, password: str) -> dict[str, str]:
    auth_rate_limiter._hits.clear()
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture(scope="session")
def analyst(client: TestClient) -> dict[str, str]:
    """Headers of the demo analyst."""
    headers = sign_in(client, DEMO_EMAIL, DEMO_PASSWORD)
    workspace = client.get("/api/v1/workspaces", headers=headers).json()[0]
    return {**headers, "X-Workspace-Id": workspace["id"]}
