import uuid
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.enums import AlertState, Severity
from chainscope.models.address import Address
from chainscope.models.alert import Alert
from chainscope.models.block import Block
from chainscope.models.network import IndexerCheckpoint
from chainscope.models.risk import RiskFinding
from chainscope.models.token import TokenTransfer
from chainscope.models.transaction import Transaction, TransactionReceipt


class AnalyticsService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def summary(
        self,
        workspace_id: uuid.UUID,
        network_id: str | None,
        start_time: datetime,
        end_time: datetime,
    ) -> dict:
        block_conditions = [Block.is_canonical.is_(True), Block.timestamp.between(start_time, end_time)]
        tx_conditions = [
            Transaction.is_canonical.is_(True),
            Transaction.occurred_at.between(start_time, end_time),
        ]
        transfer_conditions = [
            TokenTransfer.is_canonical.is_(True),
            TokenTransfer.occurred_at.between(start_time, end_time),
        ]
        if network_id:
            block_conditions.append(Block.network_id == network_id)
            tx_conditions.append(Transaction.network_id == network_id)
            transfer_conditions.append(TokenTransfer.network_id == network_id)

        indexed_block_count = (
            await self._session.execute(select(func.count()).where(*block_conditions))
        ).scalar_one()
        indexed_tx_count = (
            await self._session.execute(select(func.count()).where(*tx_conditions))
        ).scalar_one()
        token_transfer_count = (
            await self._session.execute(select(func.count()).where(*transfer_conditions))
        ).scalar_one()

        unique_from = await self._session.execute(
            select(Transaction.from_address).where(*tx_conditions).distinct()
        )
        unique_to = await self._session.execute(
            select(Transaction.to_address).where(*tx_conditions).distinct()
        )
        unique_addresses = {row[0] for row in unique_from.all()} | {
            row[0] for row in unique_to.all() if row[0]
        }

        top_addresses_result = await self._session.execute(
            select(Address.address, (Address.incoming_tx_count + Address.outgoing_tx_count).label("total"))
            .where(Address.network_id == network_id if network_id else True)
            .order_by((Address.incoming_tx_count + Address.outgoing_tx_count).desc())
            .limit(10)
        )
        top_addresses = [{"address": row[0], "transaction_count": row[1]} for row in top_addresses_result.all()]

        riskiest_result = await self._session.execute(
            select(Address.address, Address.current_risk_score, Address.current_risk_level)
            .where(Address.current_risk_score > 0, Address.network_id == network_id if network_id else True)
            .order_by(Address.current_risk_score.desc())
            .limit(10)
        )
        riskiest = [
            {"address": address, "risk_score": score, "risk_level": level.value}
            for address, score, level in riskiest_result.all()
        ]

        bucket = func.date_trunc("hour" if end_time - start_time <= timedelta(days=2) else "day", Transaction.occurred_at)
        activity_result = await self._session.execute(
            select(bucket, func.count(), func.sum(Transaction.value))
            .where(*tx_conditions)
            .group_by(bucket)
            .order_by(bucket)
        )
        activity = [
            {"start": start, "transaction_count": count, "native_value": value}
            for start, count, value in activity_result.all()
        ]

        severity_result = await self._session.execute(
            select(RiskFinding.severity, func.count())
            .where(RiskFinding.workspace_id == workspace_id)
            .group_by(RiskFinding.severity)
        )
        findings_by_severity = {row[0].value: row[1] for row in severity_result.all()}

        alert_state_result = await self._session.execute(
            select(Alert.state, func.count())
            .where(Alert.workspace_id == workspace_id)
            .group_by(Alert.state)
        )
        alerts_by_state = {row[0].value: row[1] for row in alert_state_result.all()}

        fee_result = await self._session.execute(
            select(func.avg(TransactionReceipt.transaction_fee)).where(
                TransactionReceipt.is_canonical.is_(True)
            )
        )
        average_fee = fee_result.scalar_one()

        failure_result = await self._session.execute(
            select(TransactionReceipt.status, func.count())
            .where(TransactionReceipt.is_canonical.is_(True))
            .group_by(TransactionReceipt.status)
        )
        failure_counts = dict(failure_result.all())
        total_receipts = sum(failure_counts.values())
        failed_pct = (
            (failure_counts.get(False, 0) / total_receipts * 100.0) if total_receipts else 0.0
        )

        indexer_lag = 0
        rpc_error_rate = 0.0
        if network_id:
            checkpoint_result = await self._session.execute(
                select(IndexerCheckpoint).where(IndexerCheckpoint.network_id == network_id)
            )
            checkpoint = checkpoint_result.scalar_one_or_none()
            if checkpoint is not None:
                indexer_lag = max(checkpoint.latest_observed_block - checkpoint.latest_indexed_block, 0)
                rpc_error_rate = float(checkpoint.retry_attempts)

        return {
            "indexed_block_count": indexed_block_count,
            "indexed_transaction_count": indexed_tx_count,
            "token_transfer_count": token_transfer_count,
            "unique_observed_addresses": len(unique_addresses),
            "top_addresses_by_transaction_count": top_addresses,
            "riskiest_addresses": riskiest,
            "activity": activity,
            "risk_findings_by_severity": findings_by_severity,
            "alert_counts_by_state": alerts_by_state,
            "average_transaction_fee": str(average_fee) if average_fee is not None else None,
            "failed_transaction_percentage": failed_pct,
            "indexer_lag_blocks": indexer_lag,
            "rpc_error_rate": rpc_error_rate,
            "note": "figures reflect indexed data only and may lag behind the live chain",
        }
