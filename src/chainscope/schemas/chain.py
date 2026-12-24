from datetime import datetime

from pydantic import BaseModel

from chainscope.schemas.types import AmountStr


class BlockResponse(BaseModel):
    network_id: str
    block_number: int
    block_hash: str
    parent_hash: str
    timestamp: datetime
    gas_used: int
    gas_limit: int
    transaction_count: int
    is_canonical: bool
    confirmation_state: str

    model_config = {"from_attributes": True}


class TransactionResponse(BaseModel):
    network_id: str
    tx_hash: str
    block_number: int
    from_address: str
    to_address: str | None
    value: AmountStr
    gas_limit: int
    gas_price: AmountStr
    nonce: int
    is_contract_creation: bool
    created_contract_address: str | None
    is_canonical: bool
    failed: bool
    occurred_at: datetime

    model_config = {"from_attributes": True}


class TransactionReceiptResponse(BaseModel):
    tx_hash: str
    status: bool
    gas_used: int
    effective_gas_price: AmountStr
    transaction_fee: AmountStr
    log_count: int

    model_config = {"from_attributes": True}


class TransactionDetailResponse(BaseModel):
    transaction: TransactionResponse
    receipt: TransactionReceiptResponse | None
    confirmations: int


class TokenTransferResponse(BaseModel):
    network_id: str
    tx_hash: str
    log_index: int
    block_number: int
    token_contract_address: str
    standard: str
    from_address: str
    to_address: str
    token_id: AmountStr | None
    amount: AmountStr
    occurred_at: datetime

    model_config = {"from_attributes": True}
