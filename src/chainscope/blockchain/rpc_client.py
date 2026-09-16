import asyncio
import itertools
import random
from typing import Any

import httpx
import structlog

from chainscope.blockchain.rate_limiter import TokenBucketRateLimiter
from chainscope.common.errors import RpcChainIdMismatchError, RpcError, RpcTimeoutError
from chainscope.config.networks import NetworkConfig

logger = structlog.get_logger(__name__)

_READ_ONLY_ALLOWED_METHODS = {
    "eth_chainId",
    "eth_blockNumber",
    "eth_getBlockByNumber",
    "eth_getBlockByHash",
    "eth_getTransactionByHash",
    "eth_getTransactionReceipt",
    "eth_getBalance",
    "eth_getCode",
    "eth_getLogs",
    "eth_call",
    "net_version",
}


class JsonRpcClient:
    def __init__(self, network: NetworkConfig, client: httpx.AsyncClient | None = None) -> None:
        self._network = network
        self._client = client or httpx.AsyncClient(timeout=network.request_timeout_seconds)
        self._owns_client = client is None
        self._id_counter = itertools.count(1)
        self._rate_limiter = TokenBucketRateLimiter(
            network.rate_limit.requests_per_second, network.rate_limit.burst
        )
        self._semaphore = asyncio.Semaphore(max(network.max_batch_size, 1))

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    def _guard_method(self, method: str) -> None:
        if method not in _READ_ONLY_ALLOWED_METHODS:
            raise RpcError(f"method not permitted in read-only client: {method}")

    async def call(self, method: str, params: list[Any] | None = None) -> Any:
        self._guard_method(method)
        payload = {
            "jsonrpc": "2.0",
            "id": next(self._id_counter),
            "method": method,
            "params": params or [],
        }
        result = await self._request_with_retry([payload])
        return result[0]

    async def batch_call(self, calls: list[tuple[str, list[Any]]]) -> list[Any]:
        for method, _ in calls:
            self._guard_method(method)
        payloads = [
            {"jsonrpc": "2.0", "id": next(self._id_counter), "method": method, "params": params}
            for method, params in calls
        ]
        results: list[Any] = []
        for chunk_start in range(0, len(payloads), self._network.max_batch_size):
            chunk = payloads[chunk_start : chunk_start + self._network.max_batch_size]
            results.extend(await self._request_with_retry(chunk))
        return results

    async def _request_with_retry(self, payloads: list[dict[str, Any]]) -> list[Any]:
        policy = self._network.retry_policy
        attempt = 0
        while True:
            try:
                await self._rate_limiter.acquire()
                async with self._semaphore:
                    response = await self._client.post(self._network.rpc_url, json=payloads)
                response.raise_for_status()
                body = response.json()
                items = body if isinstance(body, list) else [body]
                by_id = {item["id"]: item for item in items}
                ordered = [by_id[p["id"]] for p in payloads]
                results: list[Any] = []
                for item in ordered:
                    if "error" in item:
                        raise RpcError(str(item["error"]))
                    results.append(item.get("result"))
                return results
            except (httpx.TimeoutException, httpx.TransportError, RpcError) as exc:
                attempt += 1
                if attempt > policy.max_retries:
                    if isinstance(exc, httpx.TimeoutException):
                        raise RpcTimeoutError(str(exc)) from exc
                    raise RpcError(str(exc)) from exc
                delay = min(policy.base_delay_seconds * (2 ** (attempt - 1)), policy.max_delay_seconds)
                delay += random.uniform(0, policy.jitter_seconds)
                logger.warning(
                    "rpc_retry", attempt=attempt, delay=delay, network=self._network.network_id
                )
                await asyncio.sleep(delay)

    async def get_chain_id(self) -> int:
        result = await self.call("eth_chainId")
        return int(result, 16)

    async def validate_chain_id(self) -> None:
        reported = await self.get_chain_id()
        if reported != self._network.chain_id:
            raise RpcChainIdMismatchError(
                f"configured chain_id={self._network.chain_id} but rpc reported {reported}"
            )

    async def get_latest_block_number(self) -> int:
        result = await self.call("eth_blockNumber")
        return int(result, 16)

    async def get_block_by_number(self, block_number: int, full_transactions: bool = True) -> Any:
        return await self.call(
            "eth_getBlockByNumber", [hex(block_number), full_transactions]
        )

    async def get_blocks_by_number(
        self, block_numbers: list[int], full_transactions: bool = True
    ) -> list[Any]:
        calls = [
            ("eth_getBlockByNumber", [hex(number), full_transactions]) for number in block_numbers
        ]
        return await self.batch_call(calls)

    async def get_transaction_receipts(self, tx_hashes: list[str]) -> list[Any]:
        calls = [("eth_getTransactionReceipt", [tx_hash]) for tx_hash in tx_hashes]
        return await self.batch_call(calls)

    async def get_balance(self, address: str, block_tag: str = "latest") -> int:
        result = await self.call("eth_getBalance", [address, block_tag])
        return int(result, 16)

    async def get_code(self, address: str, block_tag: str = "latest") -> str:
        return await self.call("eth_getCode", [address, block_tag])

    async def get_logs(self, filter_params: dict[str, Any]) -> list[Any]:
        return await self.call("eth_getLogs", [filter_params])
