import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.enums import TokenStandard, WorkspaceRole
from chainscope.common.types import utc_now
from chainscope.models.address import Address
from chainscope.models.block import Block
from chainscope.models.token import Token, TokenTransfer
from chainscope.models.transaction import Transaction, TransactionReceipt
from chainscope.models.user import User
from chainscope.models.workspace import Workspace, WorkspaceMember
from chainscope.security.password import hash_password

_FICTIONAL_NETWORK = "local-devnet"
_FICTIONAL_ADDRESSES = [
    "0x1111111111111111111111111111111111111111",
    "0x2222222222222222222222222222222222222222",
    "0x3333333333333333333333333333333333333333",
]


async def seed_development_data(session: AsyncSession) -> None:
    user = User(
        email="demo.analyst@example.com",
        password_hash=hash_password("ChangeMe1234!"),
        display_name="Demo Analyst",
        is_active=True,
    )
    session.add(user)
    await session.flush()

    workspace = Workspace(name="Demo Workspace", slug="demo-workspace")
    session.add(workspace)
    await session.flush()

    session.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role=WorkspaceRole.OWNER))

    base_time = utc_now() - timedelta(days=1)
    for i in range(3):
        block = Block(
            network_id=_FICTIONAL_NETWORK,
            block_number=1000 + i,
            block_hash=f"0x{'a' * 63}{i}",
            parent_hash=f"0x{'a' * 63}{i - 1}" if i else f"0x{'0' * 64}",
            timestamp=base_time + timedelta(seconds=i * 12),
            gas_used=21000,
            gas_limit=30000000,
            base_fee_per_gas=None,
            transaction_count=1,
            is_canonical=True,
            confirmation_state="confirmed",
            canonical_epoch=0,
            ingested_at=utc_now(),
        )
        session.add(block)
        await session.flush()

        tx_hash = f"0x{'b' * 63}{i}"
        transaction = Transaction(
            network_id=_FICTIONAL_NETWORK,
            tx_hash=tx_hash,
            block_number=block.block_number,
            block_hash=block.block_hash,
            transaction_index=0,
            from_address=_FICTIONAL_ADDRESSES[i % len(_FICTIONAL_ADDRESSES)],
            to_address=_FICTIONAL_ADDRESSES[(i + 1) % len(_FICTIONAL_ADDRESSES)],
            value=Decimal(10**18),
            gas_limit=21000,
            gas_price=Decimal(20_000_000_000),
            nonce=i,
            input_data="0x",
            is_contract_creation=False,
            created_contract_address=None,
            is_canonical=True,
            canonical_epoch=0,
            ingested_at=utc_now(),
        )
        session.add(transaction)
        session.add(
            TransactionReceipt(
                network_id=_FICTIONAL_NETWORK,
                tx_hash=tx_hash,
                status=True,
                gas_used=21000,
                effective_gas_price=Decimal(20_000_000_000),
                transaction_fee=Decimal(21000 * 20_000_000_000),
                log_count=0,
                is_canonical=True,
                canonical_epoch=0,
            )
        )

    for address in _FICTIONAL_ADDRESSES:
        session.add(Address(network_id=_FICTIONAL_NETWORK, address=address))

    await session.flush()
