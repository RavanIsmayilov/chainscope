from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.schemas.search import SearchResponse
from chainscope.security.dependencies import WorkspaceContext, get_db_session, get_workspace_context
from chainscope.services.search_service import SearchService

router = APIRouter(prefix="/search", tags=["search"])


@router.get("", response_model=SearchResponse)
async def search(
    q: str = Query(min_length=1, max_length=200),
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> SearchResponse:
    service = SearchService(session)
    results = await service.search(context.workspace_id, q)
    return SearchResponse(
        transactions=[
            {"tx_hash": t.tx_hash, "network_id": t.network_id, "block_number": t.block_number}
            for t in results["transactions"]
        ],
        blocks=[
            {"network_id": b.network_id, "block_number": b.block_number, "block_hash": b.block_hash}
            for b in results["blocks"]
        ],
        addresses=results["addresses"],
        labels=[{"label": l.label, "address": l.address} for l in results["labels"]],
        watchlists=[{"id": str(w.id), "name": w.name} for w in results["watchlists"]],
        alerts=[{"id": str(a.id), "explanation": a.explanation} for a in results["alerts"]],
        investigations=[{"id": str(i.id), "title": i.title} for i in results["investigations"]],
    )
