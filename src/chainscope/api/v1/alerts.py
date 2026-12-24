import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.enums import AlertState, WorkspaceRole
from chainscope.common.errors import NotFoundError
from chainscope.common.pagination import Page, PageParams
from chainscope.repositories.alert import AlertRepository
from chainscope.schemas.alert import AlertResponse, AlertStateTransitionResponse, AlertTransitionRequest
from chainscope.alerts.manager import AlertManager
from chainscope.config import get_settings
from chainscope.security.dependencies import (
    WorkspaceContext,
    get_db_session,
    get_workspace_context,
    require_role,
)
from chainscope.services.audit_service import AuditService

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=Page[AlertResponse])
async def list_alerts(
    page_params: PageParams = Depends(),
    state: AlertState | None = None,
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> Page[AlertResponse]:
    repository = AlertRepository(session)
    items, total = await repository.list_for_workspace(
        context.workspace_id, state, page_params.page_size, page_params.offset
    )
    return Page.build([AlertResponse.model_validate(a) for a in items], total, page_params)


@router.get("/{alert_id}", response_model=AlertResponse)
async def get_alert(
    alert_id: uuid.UUID,
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> AlertResponse:
    repository = AlertRepository(session)
    alert = await repository.get(context.workspace_id, alert_id)
    if alert is None:
        raise NotFoundError("alert not found")
    return AlertResponse.model_validate(alert)


@router.post("/{alert_id}/transitions", response_model=AlertResponse)
async def transition_alert(
    alert_id: uuid.UUID,
    body: AlertTransitionRequest,
    context: WorkspaceContext = Depends(require_role(WorkspaceRole.INVESTIGATOR)),
    session: AsyncSession = Depends(get_db_session),
) -> AlertResponse:
    manager = AlertManager(session, get_settings().alert_default_cooldown_seconds)
    alert = await manager.transition(
        context.workspace_id, alert_id, body.to_state, context.user.id, body.note
    )
    await AuditService(session).record(
        context.workspace_id,
        context.user.id,
        "alert.transition",
        "alert",
        str(alert_id),
        metadata={"to_state": body.to_state.value},
    )
    return AlertResponse.model_validate(alert)


@router.get("/{alert_id}/transitions", response_model=list[AlertStateTransitionResponse])
async def list_transitions(
    alert_id: uuid.UUID,
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> list[AlertStateTransitionResponse]:
    repository = AlertRepository(session)
    if await repository.get(context.workspace_id, alert_id) is None:
        raise NotFoundError("alert not found")
    transitions = await repository.list_transitions(alert_id)
    return [AlertStateTransitionResponse.model_validate(t) for t in transitions]
