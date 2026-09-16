from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.repositories.checkpoint import CheckpointRepository
from chainscope.schemas.network import IndexerStatusResponse, NetworkResponse
from chainscope.security.dependencies import get_current_user, get_db_session

router = APIRouter(tags=["networks"])


@router.get("/networks", response_model=list[NetworkResponse])
async def list_networks(request: Request, current_user=Depends(get_current_user)) -> list[NetworkResponse]:
    networks = request.app.state.networks
    return [
        NetworkResponse(
            network_id=n.network_id,
            display_name=n.display_name,
            chain_id=n.chain_id,
            enabled=n.enabled,
            native_currency_symbol=n.native_currency_symbol,
            confirmation_depth=n.confirmation_depth,
        )
        for n in networks.values()
    ]


@router.get("/indexer/{network_id}/status", response_model=IndexerStatusResponse)
async def indexer_status(
    network_id: str,
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> IndexerStatusResponse:
    repository = CheckpointRepository(session)
    checkpoint = await repository.get(network_id)
    if checkpoint is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no checkpoint for network")
    return IndexerStatusResponse(
        network_id=network_id,
        latest_observed_block=checkpoint.latest_observed_block,
        latest_indexed_block=checkpoint.latest_indexed_block,
        latest_confirmed_block=checkpoint.latest_confirmed_block,
        canonical_epoch=checkpoint.canonical_epoch,
        indexer_lag=max(checkpoint.latest_observed_block - checkpoint.latest_indexed_block, 0),
        retry_attempts=checkpoint.retry_attempts,
        degraded=checkpoint.degraded,
        degraded_reason=checkpoint.degraded_reason,
        last_successful_ingestion_at=(
            checkpoint.last_successful_ingestion_at.isoformat()
            if checkpoint.last_successful_ingestion_at
            else None
        ),
    )
