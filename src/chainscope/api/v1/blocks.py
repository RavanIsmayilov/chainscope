from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.types import normalize_hash
from chainscope.repositories.block import BlockRepository
from chainscope.schemas.chain import BlockResponse
from chainscope.security.dependencies import get_current_user, get_db_session

router = APIRouter(prefix="/blocks", tags=["blocks"])


@router.get("/{network_id}/by-number/{block_number}", response_model=BlockResponse)
async def get_block_by_number(
    network_id: str,
    block_number: int,
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> BlockResponse:
    repository = BlockRepository(session)
    block = await repository.get_by_number(network_id, block_number)
    if block is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "block not found")
    return BlockResponse.model_validate(block)


@router.get("/{network_id}/by-hash/{block_hash}", response_model=BlockResponse)
async def get_block_by_hash(
    network_id: str,
    block_hash: str,
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> BlockResponse:
    repository = BlockRepository(session)
    block = await repository.get_by_hash(network_id, normalize_hash(block_hash))
    if block is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "block not found")
    return BlockResponse.model_validate(block)
