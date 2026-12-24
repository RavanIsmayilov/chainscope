import asyncio

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.blockchain.batcher import BoundedConcurrencyBatcher
from chainscope.blockchain.normalizer import NormalizedBlock, normalize_block
from chainscope.blockchain.rpc_client import JsonRpcClient
from chainscope.common.enums import JobType
from chainscope.common.types import utc_now
from chainscope.config.networks import NetworkConfig
from chainscope.indexing.block_writer import BlockWriter
from chainscope.indexing.reorg_manager import ReorgManager
from chainscope.repositories.block import BlockRepository
from chainscope.repositories.checkpoint import CheckpointRepository
from chainscope.repositories.job import JobRepository
from chainscope.repositories.token import TokenRepository
from chainscope.repositories.transaction import TransactionRepository
from chainscope.repositories.watchlist import WatchlistRepository

logger = structlog.get_logger(__name__)


class ChainSyncService:
    def __init__(
        self,
        network: NetworkConfig,
        rpc_client: JsonRpcClient,
        session: AsyncSession,
        max_reorg_depth: int,
        max_concurrency: int,
    ) -> None:
        self._network = network
        self._rpc = rpc_client
        self._session = session
        self._blocks = BlockRepository(session)
        self._transactions = TransactionRepository(session)
        self._tokens = TokenRepository(session)
        self._checkpoints = CheckpointRepository(session)
        self._writer = BlockWriter(self._blocks, self._transactions, self._tokens)
        self._reorg_manager = ReorgManager(
            self._blocks, self._transactions, self._tokens, self._checkpoints, max_reorg_depth
        )
        self._batcher = BoundedConcurrencyBatcher(max_concurrency)

    async def fetch_range(self, start_block: int, end_block: int) -> list[NormalizedBlock]:
        block_numbers = list(range(start_block, end_block + 1))

        async def fetch_one(number: int) -> NormalizedBlock:
            raw = await self._rpc.get_block_by_number(number)
            return normalize_block(raw)

        fetched = await self._batcher.run(block_numbers, fetch_one)
        return sorted(fetched, key=lambda block: block.block_number)

    async def apply_block_sequentially(self, normalized: NormalizedBlock) -> None:
        existing = await self._blocks.get_by_number(
            self._network.network_id, normalized.block_number
        )
        if existing is not None and existing.block_hash == normalized.block_hash:
            return

        latest_observed = await self._rpc.get_latest_block_number()
        checkpoint = await self._checkpoints.get_or_create(self._network.network_id)

        diverged = await self._reorg_manager.detect_divergence(
            self._network.network_id, normalized
        )
        if diverged:
            logger.warning(
                "reorg_detected", network=self._network.network_id, block=normalized.block_number
            )
            resolution = await self._reorg_manager.resolve(
                self._network.network_id, normalized, self._rpc
            )
            for replay_block in resolution.replay_blocks:
                await self._writer.write_canonical_block(
                    self._network.network_id,
                    replay_block,
                    resolution.new_canonical_epoch,
                    self._rpc,
                    self._network.confirmation_depth,
                    latest_observed,
                )
            checkpoint.latest_indexed_block = resolution.replay_blocks[-1].block_number
        else:
            await self._writer.write_canonical_block(
                self._network.network_id,
                normalized,
                checkpoint.canonical_epoch,
                self._rpc,
                self._network.confirmation_depth,
                latest_observed,
            )
            checkpoint.latest_indexed_block = normalized.block_number
        await self._enqueue_analysis(normalized)

        checkpoint.latest_observed_block = max(checkpoint.latest_observed_block, latest_observed)
        checkpoint.latest_confirmed_block = max(
            checkpoint.latest_confirmed_block,
            latest_observed - self._network.confirmation_depth,
        )
        checkpoint.last_successful_ingestion_at = utc_now()
        checkpoint.retry_attempts = 0
        checkpoint.degraded = False
        checkpoint.degraded_reason = None
        await self._session.flush()

    async def _enqueue_analysis(self, block: NormalizedBlock) -> None:
        """Totals for every address of the block, and a risk check for the watched transfers."""
        transfers = [(tx.from_address, tx.to_address) for tx in block.transactions if tx.to_address]
        addresses = {address for transfer in transfers for address in transfer}
        if not addresses:
            return
        jobs = JobRepository(self._session)
        network_id = self._network.network_id
        for address in addresses:
            await jobs.enqueue(
                JobType.ADDRESS_AGGREGATE_UPDATE,
                {"network_id": network_id, "address": address},
                f"aggregate:{network_id}:{block.block_hash}:{address}",
            )

        watched = await WatchlistRepository(self._session).workspaces_watching(network_id, addresses)
        for workspace_id, watched_address in watched:
            # The other side of the transfer is what the watchlist rules are about.
            for address in {a for transfer in transfers if watched_address in transfer for a in transfer}:
                await jobs.enqueue(
                    JobType.RISK_EVALUATION,
                    {"workspace_id": str(workspace_id), "network_id": network_id, "address": address},
                    f"risk:{workspace_id}:{block.block_hash}:{address}",
                    priority=200,
                )

    async def sync_forward(self, start_block: int, end_block: int) -> None:
        fetched = await self.fetch_range(start_block, end_block)
        for normalized in fetched:
            await self.apply_block_sequentially(normalized)
            await self._session.commit()
