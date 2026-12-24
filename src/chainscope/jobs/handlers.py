import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.alerts.delivery_service import WebhookDeliveryService
from chainscope.common.enums import AlertType, Severity
from chainscope.common.errors import CanonicalEpochStaleError
from chainscope.config import Settings
from chainscope.graph.builder import GraphBuilder, GraphQuery
from chainscope.graph.patterns import detect_all_patterns
from chainscope.alerts.manager import AlertManager
from chainscope.repositories.alert import AlertRepository
from chainscope.repositories.checkpoint import CheckpointRepository
from chainscope.repositories.risk import RiskRuleRepository
from chainscope.risk.evaluation_service import RiskEvaluationService
from chainscope.services.address_service import AddressAggregationService


async def handle_address_aggregate_update(session: AsyncSession, payload: dict[str, Any]) -> None:
    service = AddressAggregationService(session)
    await service.recalculate(payload["network_id"], payload["address"])


async def handle_risk_evaluation(
    session: AsyncSession, settings: Settings, payload: dict[str, Any]
) -> None:
    network_id = payload["network_id"]
    address = payload["address"]
    workspace_id = uuid.UUID(payload["workspace_id"])

    findings = await RiskEvaluationService(session).evaluate_address(
        workspace_id, network_id, address
    )
    if not findings:
        return
    rules = {rule.id: rule for rule in await RiskRuleRepository(session).list_for_workspace(workspace_id)}
    manager = AlertManager(session, settings.alert_default_cooldown_seconds)
    for finding in findings:
        rule = rules[finding.rule_id]
        await manager.raise_alert(
            workspace_id=workspace_id,
            network_id=network_id,
            alert_type=AlertType.RISK_RULE_MATCH,
            severity=finding.severity,
            explanation=rule.description or rule.name,
            evidence_refs=finding.evidence,
            related_address=address,
            related_tx_hash=finding.related_tx_hash,
            related_rule_id=rule.id,
            cooldown_seconds=rule.cooldown_seconds,
        )


async def handle_graph_pattern_analysis(
    session: AsyncSession, settings: Settings, payload: dict[str, Any]
) -> None:
    network_id = payload["network_id"]
    address = payload["address"]
    workspace_id = uuid.UUID(payload["workspace_id"])

    checkpoints = CheckpointRepository(session)
    checkpoint = await checkpoints.get_or_create(network_id)
    epoch_at_read = checkpoint.canonical_epoch

    builder = GraphBuilder(session)
    query = GraphQuery(
        network_id=network_id,
        center_address=address,
        depth=min(payload.get("depth", 2), settings.graph_max_depth),
        max_nodes=settings.graph_max_nodes,
        max_edges=settings.graph_max_edges,
    )
    _, edges = await builder.build(query)
    patterns = detect_all_patterns(edges)

    current_epoch = (await checkpoints.get_or_create(network_id)).canonical_epoch
    if current_epoch != epoch_at_read:
        raise CanonicalEpochStaleError(
            f"canonical epoch advanced during graph analysis of {address} on {network_id}"
        )

    if patterns.circular_paths or patterns.fan_in_addresses or patterns.fan_out_addresses:
        manager = AlertManager(session, settings.alert_default_cooldown_seconds)
        await manager.raise_alert(
            workspace_id=workspace_id,
            network_id=network_id,
            alert_type=AlertType.GRAPH_PATTERN,
            severity=Severity.MEDIUM,
            explanation=f"suspicious graph pattern detected around {address}",
            evidence_refs={
                "fan_in": {k: sorted(v) for k, v in patterns.fan_in_addresses.items()},
                "fan_out": {k: sorted(v) for k, v in patterns.fan_out_addresses.items()},
                "circular_paths": patterns.circular_paths,
            },
            related_address=address,
        )


async def handle_alert_delivery(session: AsyncSession, settings: Settings, payload: dict[str, Any]) -> None:
    alert_repository = AlertRepository(session)
    alert = await alert_repository.get(uuid.UUID(payload["workspace_id"]), uuid.UUID(payload["alert_id"]))
    if alert is None:
        return
    service = WebhookDeliveryService(session, settings)
    await service.deliver_alert(alert)


async def handle_historical_recalculation(session: AsyncSession, payload: dict[str, Any]) -> None:
    address_service = AddressAggregationService(session)
    risk_service = RiskEvaluationService(session)
    workspace_id = uuid.UUID(payload["workspace_id"])
    for address in payload.get("addresses", []):
        await address_service.recalculate(payload["network_id"], address)
        await risk_service.evaluate_address(workspace_id, payload["network_id"], address)
