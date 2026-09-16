import uuid

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.enums import WorkspaceRole
from chainscope.config import Settings, get_settings
from chainscope.schemas.watchlist import (
    CsvImportResponse,
    CsvImportRowResult,
    WatchlistCreateRequest,
    WatchlistEntryCreateRequest,
    WatchlistEntryResponse,
    WatchlistResponse,
)
from chainscope.security.dependencies import WorkspaceContext, get_db_session, get_workspace_context, require_role
from chainscope.services.audit_service import AuditService
from chainscope.watchlists.service import WatchlistService

router = APIRouter(prefix="/watchlists", tags=["watchlists"])


@router.post("", response_model=WatchlistResponse)
async def create_watchlist(
    body: WatchlistCreateRequest,
    context: WorkspaceContext = Depends(require_role(WorkspaceRole.ANALYST)),
    session: AsyncSession = Depends(get_db_session),
) -> WatchlistResponse:
    service = WatchlistService(session, get_settings())
    watchlist = await service.create_watchlist(
        context.workspace_id, body.name, body.description, context.user.id
    )
    return WatchlistResponse.model_validate(watchlist)


@router.get("", response_model=list[WatchlistResponse])
async def list_watchlists(
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> list[WatchlistResponse]:
    service = WatchlistService(session, get_settings())
    watchlists = await service.list_watchlists(context.workspace_id)
    return [WatchlistResponse.model_validate(w) for w in watchlists]


@router.get("/{watchlist_id}/entries", response_model=list[WatchlistEntryResponse])
async def list_entries(
    watchlist_id: uuid.UUID,
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> list[WatchlistEntryResponse]:
    service = WatchlistService(session, get_settings())
    entries = await service.list_entries(context.workspace_id, watchlist_id)
    return [WatchlistEntryResponse.model_validate(e) for e in entries]


@router.post("/{watchlist_id}/entries", response_model=WatchlistEntryResponse)
async def add_entry(
    watchlist_id: uuid.UUID,
    body: WatchlistEntryCreateRequest,
    context: WorkspaceContext = Depends(require_role(WorkspaceRole.ANALYST)),
    session: AsyncSession = Depends(get_db_session),
) -> WatchlistEntryResponse:
    service = WatchlistService(session, get_settings())
    entry = await service.add_entry(
        context.workspace_id,
        watchlist_id,
        body.network_id,
        body.address,
        body.reason,
        body.severity,
        body.expires_at,
        context.user.id,
    )
    await AuditService(session).record(
        context.workspace_id, context.user.id, "watchlist.entry.add", "watchlist_entry", str(entry.id)
    )
    return WatchlistEntryResponse.model_validate(entry)


@router.delete("/{watchlist_id}/entries/{entry_id}")
async def remove_entry(
    watchlist_id: uuid.UUID,
    entry_id: uuid.UUID,
    context: WorkspaceContext = Depends(require_role(WorkspaceRole.ANALYST)),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    service = WatchlistService(session, get_settings())
    await service.remove_entry(context.workspace_id, watchlist_id, entry_id)
    return {"status": "removed"}


@router.post("/{watchlist_id}/import", response_model=CsvImportResponse)
async def import_csv(
    watchlist_id: uuid.UUID,
    file: UploadFile = File(...),
    context: WorkspaceContext = Depends(require_role(WorkspaceRole.ANALYST)),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> CsvImportResponse:
    service = WatchlistService(session, settings)
    file_bytes = await file.read()
    result = await service.import_csv(context.workspace_id, watchlist_id, file_bytes, context.user.id)
    return CsvImportResponse(
        total_rows=result.total_rows,
        imported_rows=result.imported_rows,
        failed_rows=result.failed_rows,
        row_results=[CsvImportRowResult(**r) for r in result.row_results],
    )
