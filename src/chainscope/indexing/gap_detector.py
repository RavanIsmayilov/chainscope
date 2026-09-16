from dataclasses import dataclass

from chainscope.repositories.block import BlockRepository


@dataclass(frozen=True)
class BlockGap:
    start_block: int
    end_block: int


async def detect_gaps(
    block_repository: BlockRepository, network_id: str, from_block: int, to_block: int
) -> list[BlockGap]:
    blocks = await block_repository.list_range(network_id, from_block, to_block)
    present = {block.block_number for block in blocks}
    gaps: list[BlockGap] = []
    gap_start: int | None = None
    for number in range(from_block, to_block + 1):
        if number not in present:
            if gap_start is None:
                gap_start = number
        elif gap_start is not None:
            gaps.append(BlockGap(gap_start, number - 1))
            gap_start = None
    if gap_start is not None:
        gaps.append(BlockGap(gap_start, to_block))
    return gaps
