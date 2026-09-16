from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.analytics.service import AnalyticsService
from chainscope.schemas.analytics import AnalyticsSummaryRequest, AnalyticsSummaryResponse
from chainscope.security.dependencies import WorkspaceContext, get_db_session, get_workspace_context

router = APIRouter(prefix="/analytics", tags=["analytics"])

_RANGE_TO_TIMEDELTA = {
    "last_hour": timedelta(hours=1),
    "last_24h": timedelta(hours=24),
    "last_7d": timedelta(days=7),
    "last_30d": timedelta(days=30),
}


@router.post("/summary", response_model=AnalyticsSummaryResponse)
async def analytics_summary(
    body: AnalyticsSummaryRequest,
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> AnalyticsSummaryResponse:
    now = datetime.now(UTC)
    if body.range == "custom" and body.start_time and body.end_time:
        start_time, end_time = body.start_time, body.end_time
    else:
        delta = _RANGE_TO_TIMEDELTA.get(body.range, timedelta(hours=24))
        start_time, end_time = now - delta, now

    service = AnalyticsService(session)
    result = await service.summary(context.workspace_id, body.network_id, start_time, end_time)
    return AnalyticsSummaryResponse(**result)
