import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.alerts.ssrf_guard import validate_webhook_url
from chainscope.common.enums import WorkspaceRole
from chainscope.common.errors import NotFoundError
from chainscope.config import Settings, get_settings
from chainscope.models.alert import AlertDelivery, WebhookChannel
from chainscope.repositories.alert import WebhookRepository
from chainscope.schemas.alert import (
    AlertDeliveryResponse,
    WebhookChannelCreateRequest,
    WebhookChannelResponse,
)
from chainscope.security.dependencies import (
    WorkspaceContext,
    get_db_session,
    get_workspace_context,
    require_role,
)
from chainscope.security.encryption import encrypt_secret, mask_secret
from chainscope.services.audit_service import AuditService

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/channels", response_model=WebhookChannelResponse)
async def create_channel(
    body: WebhookChannelCreateRequest,
    context: WorkspaceContext = Depends(require_role(WorkspaceRole.OWNER)),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> WebhookChannelResponse:
    validate_webhook_url(body.url)
    repository = WebhookRepository(session)
    encrypted = encrypt_secret(settings.encryption_key, body.secret)
    channel = await repository.create_channel(
        WebhookChannel(
            workspace_id=context.workspace_id, name=body.name, url=body.url, encrypted_secret=encrypted
        )
    )
    await AuditService(session).record(
        context.workspace_id, context.user.id, "webhook_channel.create", "webhook_channel", str(channel.id)
    )
    return WebhookChannelResponse(
        id=channel.id, name=channel.name, url=channel.url, masked_secret=mask_secret(body.secret), enabled=channel.enabled
    )


@router.get("/channels", response_model=list[WebhookChannelResponse])
async def list_channels(
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> list[WebhookChannelResponse]:
    repository = WebhookRepository(session)
    channels = await repository.list_channels(context.workspace_id)
    return [
        WebhookChannelResponse(id=c.id, name=c.name, url=c.url, masked_secret="********", enabled=c.enabled)
        for c in channels
    ]


@router.get("/channels/{channel_id}/deliveries", response_model=list[AlertDeliveryResponse])
async def list_deliveries_for_channel(
    channel_id: uuid.UUID,
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> list[AlertDeliveryResponse]:
    repository = WebhookRepository(session)
    channel = await repository.get_channel(context.workspace_id, channel_id)
    if channel is None:
        raise NotFoundError("webhook channel not found")

    result = await session.execute(
        select(AlertDelivery).where(AlertDelivery.webhook_channel_id == channel_id)
    )
    return [AlertDeliveryResponse.model_validate(d) for d in result.scalars().all()]
