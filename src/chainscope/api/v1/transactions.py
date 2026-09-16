from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.pagination import Page, PageParams
from chainscope.common.types import normalize_hash
from chainscope.repositories.checkpoint import CheckpointRepository
from chainscope.repositories.transaction import TransactionRepository
from chainscope.schemas.chain import TransactionDetailResponse, TransactionReceiptResponse, TransactionResponse
from chainscope.security.dependencies import get_current_user, get_db_session

router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.get("", response_model=Page[TransactionResponse])
async def search_transactions(
    page_params: PageParams = Depends(),
    network_id: str | None = None,
    from_block: int | None = None,
    to_block: int | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    address: str | None = None,
    min_value: Decimal | None = None,
    max_value: Decimal | None = None,
    success: bool | None = None,
    is_contract_interaction: bool | None = None,
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Page[TransactionResponse]:
    repository = TransactionRepository(session)
    items, total = await repository.search_filtered(
        network_id,
        from_block,
        to_block,
        start_time,
        end_time,
        address,
        min_value,
        max_value,
        success,
        is_contract_interaction,
        page_params.page_size,
        page_params.offset,
    )
    return Page.build([TransactionResponse.model_validate(t) for t in items], total, page_params)


@router.get("/{network_id}/{tx_hash}", response_model=TransactionDetailResponse)
async def get_transaction(
    network_id: str,
    tx_hash: str,
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> TransactionDetailResponse:
    repository = TransactionRepository(session)
    normalized_hash = normalize_hash(tx_hash)
    transaction = await repository.get_by_hash(network_id, normalized_hash)
    if transaction is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "transaction not found")
    receipt = await repository.get_receipt(network_id, normalized_hash)

    checkpoints = CheckpointRepository(session)
    checkpoint = await checkpoints.get(network_id)
    confirmations = 0
    if checkpoint is not None:
        confirmations = max(checkpoint.latest_observed_block - transaction.block_number, 0)

    return TransactionDetailResponse(
        transaction=TransactionResponse.model_validate(transaction),
        receipt=TransactionReceiptResponse.model_validate(receipt) if receipt else None,
        confirmations=confirmations,
    )
