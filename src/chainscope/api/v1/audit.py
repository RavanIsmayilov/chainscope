from fastapi import APIRouter, Depends

from chainscope.common.pagination import Page, PageParams
from chainscope.repositories.audit import AuditRepository
from chainscope.schemas.audit import AuditLogResponse
from chainscope.security.dependencies import WorkspaceContext, get_db_session, get_workspace_context
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=Page[AuditLogResponse])
async def list_audit_logs(
    page_params: PageParams = Depends(),
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> Page[AuditLogResponse]:
    repository = AuditRepository(session)
    items, total = await repository.list_for_workspace(
        context.workspace_id, page_params.page_size, page_params.offset
    )
    return Page.build([AuditLogResponse.model_validate(i) for i in items], total, page_params)
