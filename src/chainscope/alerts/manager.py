import hashlib
import uuid
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.enums import AlertState, AlertType, Severity
from chainscope.common.errors import ConflictError
from chainscope.common.types import utc_now
from chainscope.models.alert import Alert, AlertStateTransition
from chainscope.repositories.alert import AlertRepository

_VALID_TRANSITIONS: dict[AlertState, set[AlertState]] = {
    AlertState.OPEN: {AlertState.ACKNOWLEDGED, AlertState.INVESTIGATING, AlertState.DISMISSED},
    AlertState.ACKNOWLEDGED: {AlertState.INVESTIGATING, AlertState.RESOLVED, AlertState.DISMISSED},
    AlertState.INVESTIGATING: {AlertState.RESOLVED, AlertState.DISMISSED},
    AlertState.RESOLVED: set(),
    AlertState.DISMISSED: set(),
}


def build_fingerprint(
    workspace_id: uuid.UUID, alert_type: AlertType, address: str | None, rule_id: uuid.UUID | None
) -> str:
    raw = f"{workspace_id}:{alert_type.value}:{address or ''}:{rule_id or ''}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class AlertManager:
    def __init__(self, session: AsyncSession, default_cooldown_seconds: int) -> None:
        self._session = session
        self._repository = AlertRepository(session)
        self._default_cooldown_seconds = default_cooldown_seconds

    async def raise_alert(
        self,
        workspace_id: uuid.UUID,
        network_id: str,
        alert_type: AlertType,
        severity: Severity,
        explanation: str,
        evidence_refs: dict,
        related_address: str | None = None,
        related_tx_hash: str | None = None,
        related_rule_id: uuid.UUID | None = None,
        cooldown_seconds: int | None = None,
    ) -> Alert | None:
        fingerprint = build_fingerprint(workspace_id, alert_type, related_address, related_rule_id)
        existing = await self._repository.get_by_fingerprint(workspace_id, fingerprint)
        now = utc_now()

        if existing is not None:
            if existing.cooldown_until is not None and existing.cooldown_until > now:
                return None
            existing.cooldown_until = now + timedelta(
                seconds=cooldown_seconds or self._default_cooldown_seconds
            )
            existing.explanation = explanation
            existing.evidence_refs = evidence_refs
            await self._session.flush()
            return existing

        alert = Alert(
            workspace_id=workspace_id,
            network_id=network_id,
            alert_type=alert_type,
            severity=severity,
            related_address=related_address,
            related_tx_hash=related_tx_hash,
            related_rule_id=related_rule_id,
            explanation=explanation,
            evidence_refs=evidence_refs,
            fingerprint=fingerprint,
            cooldown_until=now + timedelta(seconds=cooldown_seconds or self._default_cooldown_seconds),
        )
        return await self._repository.create(alert)

    async def transition(
        self,
        workspace_id: uuid.UUID,
        alert_id: uuid.UUID,
        to_state: AlertState,
        actor_user_id: uuid.UUID | None,
        note: str | None = None,
    ) -> Alert:
        alert = await self._repository.get(workspace_id, alert_id)
        if alert is None:
            raise ConflictError("alert not found")
        allowed = _VALID_TRANSITIONS.get(alert.state, set())
        if to_state not in allowed:
            raise ConflictError(f"cannot transition alert from {alert.state} to {to_state}")

        transition = AlertStateTransition(
            alert_id=alert.id,
            from_state=alert.state,
            to_state=to_state,
            actor_user_id=actor_user_id,
            note=note,
        )
        await self._repository.add_transition(transition)

        alert.state = to_state
        now = utc_now()
        if to_state == AlertState.ACKNOWLEDGED:
            alert.acknowledged_at = now
        elif to_state in (AlertState.RESOLVED, AlertState.DISMISSED):
            alert.resolved_at = now
        await self._session.flush()
        return alert
