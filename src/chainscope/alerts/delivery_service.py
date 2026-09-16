import uuid
from datetime import timedelta

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.alerts.webhook_dispatcher import dispatch_webhook
from chainscope.common.types import utc_now
from chainscope.config import Settings
from chainscope.models.alert import Alert, AlertDelivery
from chainscope.repositories.alert import AlertRepository, WebhookRepository
from chainscope.security.encryption import decrypt_secret

logger = structlog.get_logger(__name__)


class WebhookDeliveryService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._webhooks = WebhookRepository(session)
        self._alerts = AlertRepository(session)

    async def deliver_alert(self, alert: Alert) -> None:
        channels = await self._webhooks.list_channels(alert.workspace_id)
        for channel in channels:
            idempotency_key = f"{alert.id}:{channel.id}"
            delivery = await self._webhooks.get_delivery_by_idempotency_key(idempotency_key)
            if delivery is None:
                delivery = await self._webhooks.create_delivery(
                    AlertDelivery(
                        alert_id=alert.id,
                        webhook_channel_id=channel.id,
                        idempotency_key=idempotency_key,
                    )
                )
            if delivery.delivered or delivery.dead_lettered:
                continue

            secret = decrypt_secret(self._settings.encryption_key, channel.encrypted_secret)
            try:
                status_code, response_body = await dispatch_webhook(
                    url=channel.url,
                    secret=secret,
                    event_id=str(uuid.uuid4()),
                    event_type=alert.alert_type.value,
                    payload={
                        "alert_id": str(alert.id),
                        "severity": alert.severity.value,
                        "network_id": alert.network_id,
                        "related_address": alert.related_address,
                        "explanation": alert.explanation,
                    },
                    idempotency_key=idempotency_key,
                    timeout_seconds=self._settings.webhook_timeout_seconds,
                    max_redirects=self._settings.webhook_max_redirects,
                    max_response_bytes=self._settings.webhook_max_response_bytes,
                )
                delivery.attempt_count += 1
                delivery.last_attempt_at = utc_now()
                delivery.last_response_status = status_code
                delivery.delivered = 200 <= status_code < 300
                delivery.history = delivery.history + [
                    {"attempt": delivery.attempt_count, "status": status_code, "at": utc_now().isoformat()}
                ]
            except Exception as exc:
                logger.warning("webhook_delivery_failed", channel_id=str(channel.id), error=str(exc))
                delivery.attempt_count += 1
                delivery.last_attempt_at = utc_now()
                delivery.history = delivery.history + [
                    {"attempt": delivery.attempt_count, "error": str(exc), "at": utc_now().isoformat()}
                ]
                if delivery.attempt_count >= self._settings.webhook_max_attempts:
                    delivery.dead_lettered = True
            await self._session.flush()
