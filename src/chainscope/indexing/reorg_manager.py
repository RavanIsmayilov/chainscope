from dataclasses import dataclass

from chainscope.blockchain.normalizer import NormalizedBlock, normalize_block
from chainscope.blockchain.rpc_client import JsonRpcClient
from chainscope.common.errors import ReorgTooDeepError
from chainscope.repositories.block import BlockRepository
from chainscope.repositories.checkpoint import CheckpointRepository
from chainscope.repositories.token import TokenRepository
from chainscope.repositories.transaction import TransactionRepository


@dataclass(frozen=True)
class ReorgResolution:
    common_ancestor_number: int
    replay_blocks: list[NormalizedBlock]
    new_canonical_epoch: int


class ReorgManager:
    def __init__(
        self,
        block_repository: BlockRepository,
        transaction_repository: TransactionRepository,
        token_repository: TokenRepository,
        checkpoint_repository: CheckpointRepository,
        max_reorg_depth: int,
    ) -> None:
        self._blocks = block_repository
        self._transactions = transaction_repository
        self._tokens = token_repository
        self._checkpoints = checkpoint_repository
        self._max_reorg_depth = max_reorg_depth

    async def detect_divergence(self, network_id: str, incoming_block: NormalizedBlock) -> bool:
        head = await self._blocks.get_canonical_head(network_id)
        if head is None:
            return False
        if head.block_number + 1 != incoming_block.block_number:
            return False
        return head.block_hash != incoming_block.parent_hash

    async def resolve(
        self, network_id: str, incoming_block: NormalizedBlock, rpc_client: JsonRpcClient
    ) -> ReorgResolution:
        replay_chain: list[NormalizedBlock] = [incoming_block]
        candidate = incoming_block
        depth = 0
        common_ancestor_number: int | None = None

        while depth < self._max_reorg_depth:
            stored_parent = await self._blocks.get_by_number(
                network_id, candidate.block_number - 1
            )
            if stored_parent is not None and stored_parent.block_hash == candidate.parent_hash:
                common_ancestor_number = stored_parent.block_number
                break
            raw_parent = await rpc_client.get_block_by_number(candidate.block_number - 1)
            parent_block = normalize_block(raw_parent)
            replay_chain.append(parent_block)
            candidate = parent_block
            depth += 1
        else:
            raise ReorgTooDeepError(
                f"reorg on network {network_id} exceeded max depth {self._max_reorg_depth}"
            )

        assert common_ancestor_number is not None
        await self._blocks.mark_non_canonical_from(network_id, common_ancestor_number + 1)
        await self._transactions.mark_non_canonical_from(network_id, common_ancestor_number + 1)
        await self._tokens.mark_non_canonical_from(network_id, common_ancestor_number + 1)

        checkpoint = await self._checkpoints.get_or_create(network_id)
        checkpoint.canonical_epoch += 1
        new_epoch = checkpoint.canonical_epoch

        return ReorgResolution(
            common_ancestor_number=common_ancestor_number,
            replay_blocks=list(reversed(replay_chain)),
            new_canonical_epoch=new_epoch,
        )
