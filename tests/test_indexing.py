import asyncio
import time
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from chainscope.cli.seed import THIEF
from chainscope.common.enums import JobState, RiskLevel
from chainscope.config import get_settings
from chainscope.config.networks import load_networks
from chainscope.database import Database
from chainscope.indexing.sync_service import ChainSyncService
from chainscope.jobs.worker import JobWorker
from chainscope.models.alert import Alert
from chainscope.models.job import Job
from chainscope.repositories.address import AddressRepository
from chainscope.repositories.block import BlockRepository
from chainscope.repositories.checkpoint import CheckpointRepository
from chainscope.repositories.transaction import TransactionRepository
from tests.conftest import NETWORK

RECEIVER = "0x" + "9" * 40
TX_HASH = "0x" + "e" * 64


class FakeRpc:
    """One new block in which the watched thief pays an unknown wallet."""

    def __init__(self, number: int, parent_hash: str) -> None:
        self.number = number
        self.block = {
            "number": hex(number),
            "hash": "0x" + "d" * 64,
            "parentHash": parent_hash,
            "timestamp": hex(int(time.time()) - 60),
            "transactions": [
                {
                    "hash": TX_HASH,
                    "blockNumber": hex(number),
                    "blockHash": "0x" + "d" * 64,
                    "transactionIndex": "0x0",
                    "from": THIEF,
                    "to": RECEIVER,
                    "value": hex(5 * 10**18),
                    "gas": "0x5208",
                    "gasPrice": "0x3b9aca00",
                    "nonce": "0x9",
                }
            ],
        }

    async def get_latest_block_number(self) -> int:
        return self.number

    async def get_block_by_number(self, number: int) -> dict[str, Any]:
        return self.block

    async def get_transaction_receipts(self, hashes: list[str]) -> list[dict[str, Any]]:
        return [
            {"transactionHash": h, "status": "0x1", "gasUsed": "0x5208", "effectiveGasPrice": "0x1"}
            for h in hashes
        ]


async def _index_and_work() -> None:
    settings = get_settings()
    database = Database(settings)
    try:
        async with database.session_scope() as session:
            checkpoint = await CheckpointRepository(session).get_or_create(NETWORK)
            number = checkpoint.latest_indexed_block + 1
            head = await BlockRepository(session).get_by_number(NETWORK, number - 1)
            assert head is not None
            network = load_networks(settings.networks_config_path)[NETWORK]
            service = ChainSyncService(network, FakeRpc(number, head.block_hash), session, 8, 2)  # type: ignore[arg-type]
            await service.sync_forward(number, number)

        worker = JobWorker(database, settings)
        running = asyncio.create_task(worker.run())
        async with asyncio.timeout(30):
            while True:
                async with database.session_scope() as session:
                    left = await session.scalar(
                        select(func.count()).select_from(Job).where(Job.state != JobState.COMPLETED)
                    )
                if left == 0:
                    break
                await asyncio.sleep(0.1)
        worker.request_shutdown()
        await running

        async with database.session_scope() as session:
            transaction = await TransactionRepository(session).get_by_hash(NETWORK, TX_HASH)
            assert transaction is not None
            assert abs(transaction.occurred_at.timestamp() - time.time()) < 120
            address = await AddressRepository(session).get_or_create(NETWORK, RECEIVER)
            assert int(address.native_received) == 5 * 10**18
            assert address.current_risk_level is RiskLevel.LOW
            alert = await session.scalar(select(Alert).where(Alert.related_address == RECEIVER))
            assert alert is not None
            assert "watchlist" in alert.explanation
    finally:
        await database.dispose()


def test_new_block_with_a_watched_address_raises_an_alert(client: TestClient) -> None:
    asyncio.run(_index_and_work())
