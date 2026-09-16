import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")
R = TypeVar("R")


class BoundedConcurrencyBatcher:
    def __init__(self, max_concurrency: int) -> None:
        self._semaphore = asyncio.Semaphore(max(max_concurrency, 1))

    async def run(
        self, items: list[T], worker: Callable[[T], Awaitable[R]]
    ) -> list[R]:
        async def guarded(item: T) -> R:
            async with self._semaphore:
                return await worker(item)

        return await asyncio.gather(*(guarded(item) for item in items))
