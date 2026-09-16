from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from chainscope.common.types import hex_to_int, normalize_address, normalize_hash


@dataclass(frozen=True)
class NormalizedTransaction:
    tx_hash: str
    block_number: int
    block_hash: str
    transaction_index: int
    from_address: str
    to_address: str | None
    value: int
    gas_limit: int
    gas_price: int
    nonce: int
    input_data: str
    is_contract_creation: bool


@dataclass(frozen=True)
class NormalizedBlock:
    block_number: int
    block_hash: str
    parent_hash: str
    timestamp: datetime
    gas_used: int
    gas_limit: int
    base_fee_per_gas: int | None
    transactions: list[NormalizedTransaction] = field(default_factory=list)


@dataclass(frozen=True)
class NormalizedReceipt:
    tx_hash: str
    status: bool
    gas_used: int
    effective_gas_price: int
    logs: list[dict[str, Any]]


def normalize_block(raw: dict[str, Any]) -> NormalizedBlock:
    transactions: list[NormalizedTransaction] = []
    for raw_tx in raw.get("transactions", []):
        if isinstance(raw_tx, str):
            continue
        to_address = raw_tx.get("to")
        transactions.append(
            NormalizedTransaction(
                tx_hash=normalize_hash(raw_tx["hash"]),
                block_number=hex_to_int(raw_tx["blockNumber"]),
                block_hash=normalize_hash(raw_tx["blockHash"]),
                transaction_index=hex_to_int(raw_tx["transactionIndex"]),
                from_address=normalize_address(raw_tx["from"]),
                to_address=normalize_address(to_address) if to_address else None,
                value=hex_to_int(raw_tx.get("value", "0x0")),
                gas_limit=hex_to_int(raw_tx.get("gas", "0x0")),
                gas_price=hex_to_int(raw_tx.get("gasPrice", "0x0")),
                nonce=hex_to_int(raw_tx.get("nonce", "0x0")),
                input_data=raw_tx.get("input", "0x"),
                is_contract_creation=to_address is None,
            )
        )
    base_fee = raw.get("baseFeePerGas")
    return NormalizedBlock(
        block_number=hex_to_int(raw["number"]),
        block_hash=normalize_hash(raw["hash"]),
        parent_hash=normalize_hash(raw["parentHash"]),
        timestamp=datetime.fromtimestamp(hex_to_int(raw["timestamp"]), tz=UTC),
        gas_used=hex_to_int(raw.get("gasUsed", "0x0")),
        gas_limit=hex_to_int(raw.get("gasLimit", "0x0")),
        base_fee_per_gas=hex_to_int(base_fee) if base_fee else None,
        transactions=transactions,
    )


def normalize_receipt(raw: dict[str, Any]) -> NormalizedReceipt:
    status_raw = raw.get("status")
    status = bool(hex_to_int(status_raw)) if status_raw is not None else True
    return NormalizedReceipt(
        tx_hash=normalize_hash(raw["transactionHash"]),
        status=status,
        gas_used=hex_to_int(raw.get("gasUsed", "0x0")),
        effective_gas_price=hex_to_int(raw.get("effectiveGasPrice", "0x0")),
        logs=raw.get("logs", []),
    )
