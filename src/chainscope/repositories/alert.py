import uuid

from sqlalchemy import select

from chainscope.common.enums import AlertState
from chainscope.models.alert import Alert, AlertDelivery, AlertStateTransition, WebhookChannel
from chainscope.repositories.base import BaseRepository


class AlertRepository(BaseRepository):
    async def get(self, workspace_id: uuid.UUID, alert_id: uuid.UUID) -> Alert | None:
        result = await self._session.execute(
            select(Alert).where(Alert.id == alert_id, Alert.workspace_id == workspace_id)
        )
        return result.scalar_one_or_none()

    async def get_by_fingerprint(self, workspace_id: uuid.UUID, fingerprint: str) -> Alert | None:
        result = await self._session.execute(
            select(Alert).where(Alert.workspace_id == workspace_id, Alert.fingerprint == fingerprint)
        )
        return result.scalar_one_or_none()

    async def create(self, alert: Alert) -> Alert:
        self._session.add(alert)
        await self._session.flush()
        return alert

    async def list_for_workspace(
        self, workspace_id: uuid.UUID, state: AlertState | None, limit: int, offset: int
    ) -> tuple[list[Alert], int]:
        conditions = [Alert.workspace_id == workspace_id]
        if state is not None:
            conditions.append(Alert.state == state)
        count_result = await self._session.execute(select(Alert.id).where(*conditions))
        total = len(count_result.scalars().all())
        result = await self._session.execute(
            select(Alert)
            .where(*conditions)
            .order_by(Alert.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all()), total

    async def add_transition(self, transition: AlertStateTransition) -> AlertStateTransition:
        self._session.add(transition)
        await self._session.flush()
        return transition

    async def list_transitions(self, alert_id: uuid.UUID) -> list[AlertStateTransition]:
        result = await self._session.execute(
            select(AlertStateTransition)
            .where(AlertStateTransition.alert_id == alert_id)
            .order_by(AlertStateTransition.created_at.asc())
        )
        return list(result.scalars().all())


class WebhookRepository(BaseRepository):
    async def create_channel(self, channel: WebhookChannel) -> WebhookChannel:
        self._session.add(channel)
        await self._session.flush()
        return channel

    async def list_channels(self, workspace_id: uuid.UUID) -> list[WebhookChannel]:
        result = await self._session.execute(
            select(WebhookChannel).where(
                WebhookChannel.workspace_id == workspace_id, WebhookChannel.enabled.is_(True)
            )
        )
        return list(result.scalars().all())

    async def get_channel(
        self, workspace_id: uuid.UUID, channel_id: uuid.UUID
    ) -> WebhookChannel | None:
        result = await self._session.execute(
            select(WebhookChannel).where(
                WebhookChannel.id == channel_id, WebhookChannel.workspace_id == workspace_id
            )
        )
        return result.scalar_one_or_none()

    async def create_delivery(self, delivery: AlertDelivery) -> AlertDelivery:
        self._session.add(delivery)
        await self._session.flush()
        return delivery

    async def get_delivery_by_idempotency_key(self, key: str) -> AlertDelivery | None:
        result = await self._session.execute(
            select(AlertDelivery).where(AlertDelivery.idempotency_key == key)
        )
        return result.scalar_one_or_none()

    async def list_deliveries_for_alert(self, alert_id: uuid.UUID) -> list[AlertDelivery]:
        result = await self._session.execute(
            select(AlertDelivery).where(AlertDelivery.alert_id == alert_id)
        )
        return list(result.scalars().all())
