from dataclasses import dataclass
from typing import Any

from chainscope.blockchain.constants import (
    ERC20_TRANSFER_TOPIC0,
    ERC721_TRANSFER_TOPIC0,
    ERC1155_TRANSFER_BATCH_TOPIC0,
    ERC1155_TRANSFER_SINGLE_TOPIC0,
)
from chainscope.common.enums import TokenStandard
from chainscope.common.types import normalize_address


@dataclass(frozen=True)
class DecodedTokenTransfer:
    standard: TokenStandard
    token_contract_address: str
    from_address: str
    to_address: str
    token_id: int | None
    amount: int
    log_index: int


def _topic_to_address(topic: str) -> str:
    return normalize_address("0x" + topic[-40:])


def _data_word(data_hex: str, index: int) -> int:
    raw = data_hex[2:] if data_hex.startswith("0x") else data_hex
    start = index * 64
    chunk = raw[start : start + 64]
    return int(chunk, 16) if chunk else 0


def decode_log(log: dict[str, Any]) -> list[DecodedTokenTransfer]:
    topics: list[str] = log.get("topics", [])
    if not topics:
        return []
    topic0 = topics[0].lower()
    contract_address = normalize_address(log["address"])
    log_index = int(log.get("logIndex", "0x0"), 16)
    data = log.get("data", "0x")

    if topic0 == ERC20_TRANSFER_TOPIC0 and len(topics) == 3:
        from_address = _topic_to_address(topics[1])
        to_address = _topic_to_address(topics[2])
        amount = _data_word(data, 0)
        return [
            DecodedTokenTransfer(
                standard=TokenStandard.ERC20,
                token_contract_address=contract_address,
                from_address=from_address,
                to_address=to_address,
                token_id=None,
                amount=amount,
                log_index=log_index,
            )
        ]

    if topic0 == ERC721_TRANSFER_TOPIC0 and len(topics) == 4:
        from_address = _topic_to_address(topics[1])
        to_address = _topic_to_address(topics[2])
        token_id = int(topics[3], 16)
        return [
            DecodedTokenTransfer(
                standard=TokenStandard.ERC721,
                token_contract_address=contract_address,
                from_address=from_address,
                to_address=to_address,
                token_id=token_id,
                amount=1,
                log_index=log_index,
            )
        ]

    if topic0 == ERC1155_TRANSFER_SINGLE_TOPIC0 and len(topics) == 4:
        from_address = _topic_to_address(topics[2])
        to_address = _topic_to_address(topics[3])
        token_id = _data_word(data, 0)
        amount = _data_word(data, 1)
        return [
            DecodedTokenTransfer(
                standard=TokenStandard.ERC1155,
                token_contract_address=contract_address,
                from_address=from_address,
                to_address=to_address,
                token_id=token_id,
                amount=amount,
                log_index=log_index,
            )
        ]

    if topic0 == ERC1155_TRANSFER_BATCH_TOPIC0 and len(topics) == 4:
        from_address = _topic_to_address(topics[2])
        to_address = _topic_to_address(topics[3])
        raw = data[2:] if data.startswith("0x") else data
        offset_ids = int(raw[0:64], 16) if len(raw) >= 64 else 0
        offset_amounts = int(raw[64:128], 16) if len(raw) >= 128 else 0
        ids_start = offset_ids * 2
        ids_len = int(raw[ids_start : ids_start + 64], 16) if raw[ids_start:] else 0
        amounts_start = offset_amounts * 2
        amounts_len = (
            int(raw[amounts_start : amounts_start + 64], 16) if raw[amounts_start:] else 0
        )
        ids = [
            int(raw[ids_start + 64 + i * 64 : ids_start + 64 + i * 64 + 64], 16)
            for i in range(ids_len)
        ]
        amounts = [
            int(raw[amounts_start + 64 + i * 64 : amounts_start + 64 + i * 64 + 64], 16)
            for i in range(amounts_len)
        ]
        return [
            DecodedTokenTransfer(
                standard=TokenStandard.ERC1155,
                token_contract_address=contract_address,
                from_address=from_address,
                to_address=to_address,
                token_id=token_id,
                amount=amount,
                log_index=log_index,
            )
            for token_id, amount in zip(ids, amounts, strict=True)
        ]

    return []
