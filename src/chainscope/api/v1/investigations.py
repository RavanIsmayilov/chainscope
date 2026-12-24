import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.enums import WorkspaceRole
from chainscope.common.pagination import Page, PageParams
from chainscope.schemas.investigation import (
    InvestigationCreateRequest,
    InvestigationNoteCreateRequest,
    InvestigationNoteResponse,
    InvestigationResponse,
    InvestigationStatusUpdateRequest,
)
from chainscope.security.dependencies import (
    WorkspaceContext,
    get_db_session,
    get_workspace_context,
    require_role,
)
from chainscope.services.audit_service import AuditService
from chainscope.investigations.service import InvestigationService

router = APIRouter(prefix="/investigations", tags=["investigations"])


@router.post("", response_model=InvestigationResponse)
async def create_investigation(
    body: InvestigationCreateRequest,
    context: WorkspaceContext = Depends(require_role(WorkspaceRole.INVESTIGATOR)),
    session: AsyncSession = Depends(get_db_session),
) -> InvestigationResponse:
    service = InvestigationService(session)
    investigation = await service.create(
        context.workspace_id,
        body.title,
        body.description,
        body.priority,
        context.user.id,
        body.related_addresses,
    )
    await AuditService(session).record(
        context.workspace_id,
        context.user.id,
        "investigation.create",
        "investigation",
        str(investigation.id),
    )
    return InvestigationResponse.model_validate(investigation)


@router.get("", response_model=Page[InvestigationResponse])
async def list_investigations(
    page_params: PageParams = Depends(),
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> Page[InvestigationResponse]:
    service = InvestigationService(session)
    items, total = await service.list_for_workspace(
        context.workspace_id, page_params.page_size, page_params.offset
    )
    return Page.build([InvestigationResponse.model_validate(i) for i in items], total, page_params)


@router.get("/{investigation_id}", response_model=InvestigationResponse)
async def get_investigation(
    investigation_id: uuid.UUID,
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> InvestigationResponse:
    service = InvestigationService(session)
    investigation = await service.get(context.workspace_id, investigation_id)
    return InvestigationResponse.model_validate(investigation)


@router.post("/{investigation_id}/status", response_model=InvestigationResponse)
async def update_status(
    investigation_id: uuid.UUID,
    body: InvestigationStatusUpdateRequest,
    context: WorkspaceContext = Depends(require_role(WorkspaceRole.INVESTIGATOR)),
    session: AsyncSession = Depends(get_db_session),
) -> InvestigationResponse:
    service = InvestigationService(session)
    investigation = await service.update_status(
        context.workspace_id, investigation_id, body.status, context.user.id
    )
    return InvestigationResponse.model_validate(investigation)


@router.post("/{investigation_id}/notes", response_model=InvestigationNoteResponse)
async def add_note(
    investigation_id: uuid.UUID,
    body: InvestigationNoteCreateRequest,
    context: WorkspaceContext = Depends(require_role(WorkspaceRole.INVESTIGATOR)),
    session: AsyncSession = Depends(get_db_session),
) -> InvestigationNoteResponse:
    service = InvestigationService(session)
    note = await service.add_note(context.workspace_id, investigation_id, body.body, context.user.id)
    return InvestigationNoteResponse.model_validate(note)


@router.get("/{investigation_id}/notes", response_model=list[InvestigationNoteResponse])
async def list_notes(
    investigation_id: uuid.UUID,
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> list[InvestigationNoteResponse]:
    service = InvestigationService(session)
    notes = await service.list_notes(context.workspace_id, investigation_id)
    return [InvestigationNoteResponse.model_validate(n) for n in notes]
