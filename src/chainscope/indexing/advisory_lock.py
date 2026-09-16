import zlib

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection


def _lock_key(network_id: str) -> int:
    return zlib.crc32(network_id.encode("utf-8")) & 0x7FFFFFFF


async def try_acquire_network_lock(connection: AsyncConnection, network_id: str) -> bool:
    result = await connection.execute(
        text("SELECT pg_try_advisory_lock(:key)"), {"key": _lock_key(network_id)}
    )
    return bool(result.scalar_one())


async def release_network_lock(connection: AsyncConnection, network_id: str) -> None:
    await connection.execute(
        text("SELECT pg_advisory_unlock(:key)"), {"key": _lock_key(network_id)}
    )
