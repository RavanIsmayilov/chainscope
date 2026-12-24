from decimal import Decimal

from chainscope.blockchain.event_decoder import decode_log
from chainscope.blockchain.normalizer import NormalizedBlock, normalize_receipt
from chainscope.blockchain.rpc_client import JsonRpcClient
from chainscope.common.types import utc_now
from chainscope.models.block import Block
from chainscope.models.transaction import Transaction, TransactionReceipt
from chainscope.models.token import TokenTransfer
from chainscope.repositories.block import BlockRepository
from chainscope.repositories.token import TokenRepository
from chainscope.repositories.transaction import TransactionRepository


class BlockWriter:
    def __init__(
        self,
        block_repository: BlockRepository,
        transaction_repository: TransactionRepository,
        token_repository: TokenRepository,
    ) -> None:
        self._blocks = block_repository
        self._transactions = transaction_repository
        self._tokens = token_repository

    async def write_canonical_block(
        self,
        network_id: str,
        normalized: NormalizedBlock,
        canonical_epoch: int,
        rpc_client: JsonRpcClient,
        confirmation_depth: int,
        latest_observed_block: int,
    ) -> None:
        confirmation_state = (
            "confirmed"
            if latest_observed_block - normalized.block_number >= confirmation_depth
            else "pending"
        )
        block = Block(
            network_id=network_id,
            block_number=normalized.block_number,
            block_hash=normalized.block_hash,
            parent_hash=normalized.parent_hash,
            timestamp=normalized.timestamp,
            gas_used=normalized.gas_used,
            gas_limit=normalized.gas_limit,
            base_fee_per_gas=str(normalized.base_fee_per_gas) if normalized.base_fee_per_gas else None,
            transaction_count=len(normalized.transactions),
            is_canonical=True,
            confirmation_state=confirmation_state,
            canonical_epoch=canonical_epoch,
            ingested_at=utc_now(),
        )
        await self._blocks.insert(block)

        if not normalized.transactions:
            return

        tx_hashes = [tx.tx_hash for tx in normalized.transactions]
        raw_receipts = await rpc_client.get_transaction_receipts(tx_hashes)

        for tx, raw_receipt in zip(normalized.transactions, raw_receipts, strict=True):
            transaction = Transaction(
                network_id=network_id,
                tx_hash=tx.tx_hash,
                block_number=tx.block_number,
                block_hash=tx.block_hash,
                transaction_index=tx.transaction_index,
                from_address=tx.from_address,
                to_address=tx.to_address,
                value=Decimal(tx.value),
                gas_limit=tx.gas_limit,
                gas_price=Decimal(tx.gas_price),
                nonce=tx.nonce,
                input_data=tx.input_data,
                is_contract_creation=tx.is_contract_creation,
                created_contract_address=None,
                occurred_at=normalized.timestamp,
                is_canonical=True,
                canonical_epoch=canonical_epoch,
                ingested_at=utc_now(),
            )
            await self._transactions.insert(transaction)

            if raw_receipt is None:
                continue
            receipt = normalize_receipt(raw_receipt)
            transaction_fee = receipt.gas_used * receipt.effective_gas_price
            if tx.is_contract_creation:
                created_address = raw_receipt.get("contractAddress")
                if created_address:
                    transaction.created_contract_address = created_address.lower()

            await self._transactions.insert_receipt(
                TransactionReceipt(
                    network_id=network_id,
                    tx_hash=tx.tx_hash,
                    status=receipt.status,
                    gas_used=receipt.gas_used,
                    effective_gas_price=Decimal(receipt.effective_gas_price),
                    transaction_fee=Decimal(transaction_fee),
                    log_count=len(receipt.logs),
                    is_canonical=True,
                    canonical_epoch=canonical_epoch,
                )
            )

            for log in receipt.logs:
                for decoded in decode_log(log):
                    token = await self._tokens.get_or_create_token(
                        network_id, decoded.token_contract_address, decoded.standard
                    )
                    await self._tokens.insert_transfer(
                        TokenTransfer(
                            network_id=network_id,
                            tx_hash=tx.tx_hash,
                            log_index=decoded.log_index,
                            block_number=tx.block_number,
                            token_contract_address=token.contract_address,
                            standard=decoded.standard,
                            from_address=decoded.from_address,
                            to_address=decoded.to_address,
                            token_id=str(decoded.token_id) if decoded.token_id is not None else None,
                            amount=Decimal(decoded.amount),
                            occurred_at=normalized.timestamp,
                            is_canonical=True,
                            canonical_epoch=canonical_epoch,
                        )
                    )
