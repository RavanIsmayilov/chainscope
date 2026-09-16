import asyncio

import structlog

from chainscope.blockchain.rpc_client import JsonRpcClient
from chainscope.common.errors import ConfigurationError
from chainscope.config.networks import NetworkConfig
from chainscope.database import Database
from chainscope.indexing.advisory_lock import release_network_lock, try_acquire_network_lock
from chainscope.indexing.gap_detector import detect_gaps
from chainscope.indexing.sync_service import ChainSyncService
from chainscope.repositories.block import BlockRepository
from chainscope.repositories.checkpoint import CheckpointRepository

logger = structlog.get_logger(__name__)


class Indexer:
    def __init__(
        self,
        database: Database,
        network: NetworkConfig,
        max_reorg_depth: int,
        batch_size: int,
        max_concurrency: int,
        poll_interval_seconds: float,
    ) -> None:
        self._database = database
        self._network = network
        self._max_reorg_depth = max_reorg_depth
        self._batch_size = batch_size
        self._max_concurrency = max_concurrency
        self._poll_interval_seconds = poll_interval_seconds
        self._stop_event = asyncio.Event()

    def request_shutdown(self) -> None:
        self._stop_event.set()

    async def run(self) -> None:
        async with self._database.engine.connect() as lock_connection:
            acquired = await try_acquire_network_lock(lock_connection, self._network.network_id)
            if not acquired:
                raise ConfigurationError(
                    f"could not acquire indexer lock for network {self._network.network_id}"
                )
            try:
                await self._run_locked()
            finally:
                await release_network_lock(lock_connection, self._network.network_id)

    async def _run_locked(self) -> None:
        rpc_client = JsonRpcClient(self._network)
        try:
            await rpc_client.validate_chain_id()
            async with self._database.session_scope() as session:
                checkpoint_repo = CheckpointRepository(session)
                checkpoint = await checkpoint_repo.get_or_create(self._network.network_id)
                if checkpoint.latest_indexed_block == 0:
                    checkpoint.latest_indexed_block = self._network.start_block - 1

            while not self._stop_event.is_set():
                async with self._database.session_scope() as session:
                    checkpoint_repo = CheckpointRepository(session)
                    checkpoint = await checkpoint_repo.get_or_create(self._network.network_id)
                    latest_observed = await rpc_client.get_latest_block_number()
                    next_block = checkpoint.latest_indexed_block + 1
                    if next_block > latest_observed:
                        await asyncio.sleep(self._poll_interval_seconds)
                        continue
                    end_block = min(next_block + self._batch_size - 1, latest_observed)

                    sync_service = ChainSyncService(
                        self._network,
                        rpc_client,
                        session,
                        self._max_reorg_depth,
                        self._max_concurrency,
                    )
                    try:
                        await sync_service.sync_forward(next_block, end_block)
                    except Exception as exc:
                        logger.error(
                            "sync_failed",
                            network=self._network.network_id,
                            start=next_block,
                            end=end_block,
                            error=str(exc),
                        )
                        checkpoint.retry_attempts += 1
                        block_repo = BlockRepository(session)
                        gaps = await detect_gaps(
                            block_repo, self._network.network_id, next_block, end_block
                        )
                        for gap in gaps:
                            await checkpoint_repo.add_failed_range(
                                self._network.network_id, gap.start_block, gap.end_block, str(exc)
                            )
                        if checkpoint.retry_attempts >= 5:
                            checkpoint.degraded = True
                            checkpoint.degraded_reason = str(exc)
                await asyncio.sleep(0)
        finally:
            await rpc_client.close()
