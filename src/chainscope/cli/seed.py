"""A fictional case for development: funds from a watched wallet reach a collector address.

Blocks go through the real writer, and scores and alerts come from the real rules.
"""

import hashlib
import random
import uuid
from collections.abc import Iterable
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.blockchain.constants import ERC20_TRANSFER_TOPIC0
from chainscope.blockchain.normalizer import NormalizedBlock, NormalizedTransaction
from chainscope.common.enums import (
    InvestigationStatus,
    LabelSource,
    RuleCategory,
    Severity,
    WorkspaceRole,
)
from chainscope.common.types import utc_now
from chainscope.config import get_settings
from chainscope.database.base import Base
from chainscope.indexing.block_writer import BlockWriter
from chainscope.investigations.service import InvestigationService
from chainscope.jobs.handlers import handle_risk_evaluation
from chainscope.models.address import AddressLabel
from chainscope.models.risk import RiskRule
from chainscope.models.user import User
from chainscope.models.watchlist import Watchlist, WatchlistEntry
from chainscope.models.workspace import Workspace, WorkspaceMember
from chainscope.repositories.block import BlockRepository
from chainscope.repositories.checkpoint import CheckpointRepository
from chainscope.repositories.token import TokenRepository
from chainscope.repositories.transaction import TransactionRepository
from chainscope.security.password import hash_password
from chainscope.services.address_service import AddressAggregationService

DEMO_EMAIL = "demo.analyst@example.com"
DEMO_PASSWORD = "ChangeMe1234!"

_NETWORK = "local-devnet"
_FIRST_BLOCK = 21_480_000
_GAS_PRICE = 14_000_000_000
_ETHER = 10**18
_DAY = 24 * 3600


def _hex(name: str, length: int) -> str:
    return "0x" + hashlib.sha256(f"chainscope-demo:{name}".encode()).hexdigest()[:length]


def _address(name: str) -> str:
    return _hex(name, 40)


THIEF = _address("thief")
COLLECTOR = _address("collector")
HOPS = [_address(f"hop-{i}") for i in range(3)]
LOOP = [_address(f"loop-{i}") for i in range(2)]
SMALL_DEPOSITORS = [_address(f"small-{i}") for i in range(8)]
EXCHANGE_DEPOSIT = _address("exchange-deposit")
EXCHANGE_HOT = _address("exchange-hot")
BRIDGE = _address("bridge")
PAYROLL = _address("payroll")
FAILING_BOT = _address("failing-bot")
STABLECOIN = _address("stablecoin")
USERS = [_address(f"user-{i}") for i in range(26)]


class _Transfer:
    def __init__(
        self,
        hours_ago: float,
        sender: str,
        recipient: str,
        ether: float,
        *,
        tokens: int = 0,
        success: bool = True,
    ) -> None:
        self.hours_ago = hours_ago
        self.sender = sender
        self.recipient = recipient
        self.wei = int(Decimal(str(ether)) * _ETHER)
        self.tokens = tokens
        self.success = success


class _SeedReceipts:
    """Stands in for the RPC client: the block writer only asks it for receipts."""

    def __init__(self) -> None:
        self.by_hash: dict[str, dict[str, Any]] = {}

    async def get_transaction_receipts(self, tx_hashes: list[str]) -> list[dict[str, Any] | None]:
        return [self.by_hash.get(tx_hash) for tx_hash in tx_hashes]


def _case_transfers() -> list[_Transfer]:
    small = [
        _Transfer(20.5 - i * 0.6, sender, COLLECTOR, ether)
        for i, (sender, ether) in enumerate(
            zip(SMALL_DEPOSITORS, [2.4, 1.1, 3.8, 0.9, 2.2, 1.7, 4.1, 0.6], strict=True)
        )
    ]
    return [
        _Transfer(31.0, BRIDGE, THIEF, 612.0),
        _Transfer(26.0, THIEF, HOPS[0], 210.0),
        _Transfer(25.8, THIEF, HOPS[1], 185.0),
        _Transfer(25.6, THIEF, HOPS[2], 120.0),
        _Transfer(24.0, THIEF, COLLECTOR, 38.5),
        *small,
        _Transfer(12.2, HOPS[0], COLLECTOR, 208.4),
        _Transfer(11.7, HOPS[1], COLLECTOR, 184.1),
        _Transfer(11.1, HOPS[2], COLLECTOR, 119.2),
        _Transfer(8.4, COLLECTOR, LOOP[0], 96.0),
        _Transfer(7.9, LOOP[0], LOOP[1], 95.4),
        _Transfer(7.1, LOOP[1], COLLECTOR, 94.8),
        _Transfer(6.95, COLLECTOR, EXCHANGE_DEPOSIT, 310.0),
        _Transfer(5.2, COLLECTOR, EXCHANGE_DEPOSIT, 145.0),
        _Transfer(4.6, EXCHANGE_DEPOSIT, EXCHANGE_HOT, 455.0),
        _Transfer(9.5, COLLECTOR, EXCHANGE_DEPOSIT, 0, tokens=240_000),
        _Transfer(10.4, HOPS[1], COLLECTOR, 0, tokens=240_000),
    ]


def _everyday_transfers(rng: random.Random) -> list[_Transfer]:
    transfers = []
    for _ in range(230):
        hours_ago = rng.uniform(1, 14 * 24)
        user = rng.choice(USERS)
        ether = round(rng.lognormvariate(-0.4, 1.0), 3)
        kind = rng.random()
        if kind < 0.35:
            transfers.append(_Transfer(hours_ago, EXCHANGE_HOT, user, ether))
        elif kind < 0.55:
            transfers.append(_Transfer(hours_ago, user, EXCHANGE_HOT, ether))
        elif kind < 0.65:
            transfers.append(_Transfer(hours_ago, user, BRIDGE, ether))
        elif kind < 0.75:
            transfers.append(_Transfer(hours_ago, user, rng.choice(USERS), 0, tokens=rng.randint(50, 4000)))
        else:
            transfers.append(_Transfer(hours_ago, user, rng.choice(USERS), ether))
    for week in range(2):
        for i, user in enumerate(USERS[:7]):
            transfers.append(_Transfer(30 + week * 7 * 24 + i * 0.01, PAYROLL, user, 1.5))
    for i in range(7):
        transfers.append(_Transfer(3 + i * 0.2, FAILING_BOT, BRIDGE, 0.05, success=False))
    # The small depositors got their funds from an exchange, like any other user.
    for sender in SMALL_DEPOSITORS:
        transfers.append(_Transfer(rng.uniform(40, 200), EXCHANGE_HOT, sender, 5.0))
    return [t for t in transfers if t.sender != t.recipient]


def _token_log(transfer: _Transfer) -> dict[str, Any]:
    return {
        "address": STABLECOIN,
        "topics": [
            ERC20_TRANSFER_TOPIC0,
            "0x" + transfer.sender[2:].rjust(64, "0"),
            "0x" + transfer.recipient[2:].rjust(64, "0"),
        ],
        "data": hex(transfer.tokens * 10**6),
        "logIndex": "0x0",
    }


async def _write_blocks(
    session: AsyncSession, transfers: Iterable[_Transfer], now: datetime, rng: random.Random
) -> None:
    receipts = _SeedReceipts()
    writer = BlockWriter(
        BlockRepository(session), TransactionRepository(session), TokenRepository(session)
    )
    ordered = sorted(transfers, key=lambda t: -t.hours_ago)
    last_block = _FIRST_BLOCK + len(ordered) - 1
    nonces: dict[str, int] = {}

    for offset, transfer in enumerate(ordered):
        number = _FIRST_BLOCK + offset
        block_hash = _hex(f"block-{number}", 64)
        tx_hash = _hex(f"tx-{number}", 64)
        gas_used = 65_000 if transfer.tokens else 21_000
        gas_price = _GAS_PRICE + rng.randint(-4, 9) * 10**9
        nonce = nonces.get(transfer.sender, 0)
        nonces[transfer.sender] = nonce + 1
        receipts.by_hash[tx_hash] = {
            "transactionHash": tx_hash,
            "status": "0x1" if transfer.success else "0x0",
            "gasUsed": hex(gas_used),
            "effectiveGasPrice": hex(gas_price),
            "logs": [_token_log(transfer)] if transfer.tokens else [],
        }
        block = NormalizedBlock(
            block_number=number,
            block_hash=block_hash,
            parent_hash=_hex(f"block-{number - 1}", 64),
            timestamp=now - timedelta(hours=transfer.hours_ago),
            gas_used=gas_used,
            gas_limit=30_000_000,
            base_fee_per_gas=10**9,
            transactions=[
                NormalizedTransaction(
                    tx_hash=tx_hash,
                    block_number=number,
                    block_hash=block_hash,
                    transaction_index=0,
                    from_address=transfer.sender,
                    to_address=STABLECOIN if transfer.tokens else transfer.recipient,
                    value=transfer.wei,
                    gas_limit=gas_used,
                    gas_price=gas_price,
                    nonce=nonce,
                    input_data="0x",
                    is_contract_creation=False,
                )
            ],
        )
        await writer.write_canonical_block(_NETWORK, block, 0, receipts, 12, last_block + 12)  # type: ignore[arg-type]

    checkpoint = await CheckpointRepository(session).get_or_create(_NETWORK)
    checkpoint.latest_indexed_block = last_block
    checkpoint.latest_observed_block = last_block
    checkpoint.latest_confirmed_block = last_block - 12
    checkpoint.last_successful_ingestion_at = now


def _rules(workspace_id: uuid.UUID, user_id: uuid.UUID) -> list[RiskRule]:
    definitions: list[tuple[str, str, Severity, int, int, dict[str, Any]]] = [
        (
            "Funds from a watched address",
            "Received funds directly from an address on a watchlist.",
            Severity.CRITICAL,
            13,
            7,
            {"category": "watchlist_funds_received"},
        ),
        (
            "Labelled as stolen funds",
            "An analyst labelled the address as part of an exploit.",
            Severity.CRITICAL,
            30,
            7,
            {"category": "labeled_address_interaction", "labels": ["Bridge exploiter"]},
        ),
        (
            "Circular transfers",
            "Funds left the address and came back through other wallets.",
            Severity.HIGH,
            12,
            7,
            {"category": "circular_transfer_pattern", "max_path_length": 5, "min_value_wei": 10 * _ETHER},
        ),
        (
            "Fast pass-through",
            "A large amount was sent on within 15 minutes of arriving.",
            Severity.HIGH,
            10,
            7,
            {
                "category": "rapid_fund_movement",
                "max_seconds_between_in_and_out": 900,
                "min_value_wei": 50 * _ETHER,
            },
        ),
        (
            "Many senders in one day",
            "At least 10 different wallets paid in within 24 hours.",
            Severity.MEDIUM,
            12,
            1,
            {"category": "fan_in_pattern", "min_distinct_senders": 10},
        ),
        (
            "Large transfer",
            "Moved 100 ETH or more in one transaction.",
            Severity.MEDIUM,
            10,
            7,
            {"category": "large_native_transfer", "min_value_wei": 100 * _ETHER},
        ),
        (
            "Repeated failures",
            "Five or more failed transactions in one day.",
            Severity.LOW,
            45,
            1,
            {"category": "repeated_failed_transactions", "min_failures_in_window": 5},
        ),
    ]
    return [
        RiskRule(
            workspace_id=workspace_id,
            name=name,
            description=description,
            category=RuleCategory(condition["category"]),
            severity=severity,
            weight=weight,
            condition_config=condition,
            observation_window_seconds=days * _DAY,
            created_by_user_id=user_id,
        )
        for name, description, severity, weight, days, condition in definitions
    ]


async def seed_development_data(session: AsyncSession) -> bool:
    """Returns False when the data is already there."""
    if (await session.execute(select(User.id).where(User.email == DEMO_EMAIL))).first():
        return False

    rng = random.Random(7)
    now = utc_now()
    user = User(
        email=DEMO_EMAIL,
        password_hash=hash_password(DEMO_PASSWORD),
        display_name="Demo Analyst",
        is_active=True,
    )
    workspace = Workspace(name="Demo Workspace", slug="demo-workspace")
    session.add_all([user, workspace])
    await session.flush()
    session.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role=WorkspaceRole.OWNER))

    transfers = [*_case_transfers(), *_everyday_transfers(rng)]
    await _write_blocks(session, transfers, now, rng)

    labels = {
        THIEF: "Bridge exploiter",
        BRIDGE: "Token bridge",
        EXCHANGE_DEPOSIT: "Exchange deposit",
        EXCHANGE_HOT: "Exchange hot wallet",
        PAYROLL: "Payroll",
        STABLECOIN: "Stablecoin contract",
    }
    session.add_all(
        AddressLabel(
            workspace_id=workspace.id,
            network_id=_NETWORK,
            address=address,
            label=label,
            source=LabelSource.MANUAL,
            created_by_user_id=user.id,
        )
        for address, label in labels.items()
    )

    stolen = Watchlist(
        workspace_id=workspace.id,
        name="Stolen funds",
        description="Wallets named in public incident reports",
        created_by_user_id=user.id,
    )
    review = Watchlist(
        workspace_id=workspace.id,
        name="Under review",
        description="Wallets that an analyst wants to follow",
        created_by_user_id=user.id,
    )
    session.add_all([stolen, review, *_rules(workspace.id, user.id)])
    await session.flush()
    session.add_all(
        [
            WatchlistEntry(
                watchlist_id=stolen.id,
                network_id=_NETWORK,
                address=THIEF,
                reason="Took 612 ETH from the token bridge",
                severity=Severity.CRITICAL,
                added_by_user_id=user.id,
            ),
            WatchlistEntry(
                watchlist_id=review.id,
                network_id=_NETWORK,
                address=FAILING_BOT,
                reason="Keeps retrying a failing bridge call",
                severity=Severity.LOW,
                added_by_user_id=user.id,
            ),
        ]
    )

    aggregation = AddressAggregationService(session)
    addresses = {a for t in transfers for a in (t.sender, t.recipient)}
    for address in sorted(addresses):
        await aggregation.recalculate(_NETWORK, address)
    for address in sorted(addresses - set(USERS)):
        await handle_risk_evaluation(
            session,
            get_settings(),
            {"workspace_id": str(workspace.id), "network_id": _NETWORK, "address": address},
        )

    investigations = InvestigationService(session)
    case = await investigations.create(
        workspace.id,
        "Bridge exploit: where did the 612 ETH go?",
        "Three wallets split the funds and one collector address joined them again.",
        3,
        user.id,
        [THIEF, *HOPS, COLLECTOR, EXCHANGE_DEPOSIT],
    )
    await investigations.update_status(workspace.id, case.id, InvestigationStatus.IN_PROGRESS, user.id)
    await investigations.add_note(
        workspace.id,
        case.id,
        "The collector sent 455 ETH to an exchange deposit address. Ask the exchange to hold it.",
        user.id,
    )
    await investigations.create(
        workspace.id,
        "Failing bridge calls",
        "One wallet repeats the same failing call. Probably a broken bot.",
        1,
        user.id,
        [FAILING_BOT],
    )
    return True


async def reset_demo_data(session: AsyncSession) -> None:
    # DELETE and not TRUNCATE: visitors keep seeing the old data until the new data is committed.
    for table in reversed(Base.metadata.sorted_tables):
        await session.execute(delete(table))
    await seed_development_data(session)
