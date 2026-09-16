import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.errors import CanonicalEpochStaleError
from chainscope.common.types import utc_now
from chainscope.models.address import AddressLabel
from chainscope.models.risk import RiskEvaluation, RiskFinding
from chainscope.models.token import TokenTransfer
from chainscope.models.transaction import Transaction, TransactionReceipt
from chainscope.repositories.address import AddressRepository
from chainscope.repositories.checkpoint import CheckpointRepository
from chainscope.repositories.risk import RiskEvaluationRepository, RiskRuleRepository
from chainscope.repositories.watchlist import WatchlistRepository
from chainscope.risk.context import AddressEvaluationContext, RecentTransfer
from chainscope.risk.registry import evaluate_condition, parse_rule_condition
from chainscope.risk.scoring import calculate_score


class RiskEvaluationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._rules = RiskRuleRepository(session)
        self._evaluations = RiskEvaluationRepository(session)
        self._addresses = AddressRepository(session)
        self._watchlists = WatchlistRepository(session)
        self._checkpoints = CheckpointRepository(session)

    async def _build_context(
        self, network_id: str, address: str, window_seconds: int, workspace_id: uuid.UUID
    ) -> AddressEvaluationContext:
        now = utc_now()
        window_start = now - timedelta(seconds=window_seconds)

        address_record = await self._addresses.get_or_create(network_id, address)

        tx_result = await self._session.execute(
            select(Transaction).where(
                Transaction.network_id == network_id,
                Transaction.is_canonical.is_(True),
                Transaction.created_at >= window_start,
                (Transaction.from_address == address) | (Transaction.to_address == address),
            )
        )
        transactions = list(tx_result.scalars().all())

        recent_transfers: list[RecentTransfer] = []
        for tx in transactions:
            receipt_result = await self._session.execute(
                select(TransactionReceipt).where(
                    TransactionReceipt.network_id == network_id,
                    TransactionReceipt.tx_hash == tx.tx_hash,
                    TransactionReceipt.is_canonical.is_(True),
                )
            )
            receipt = receipt_result.scalar_one_or_none()
            direction = "out" if tx.from_address == address else "in"
            counterparty = tx.to_address if direction == "out" else tx.from_address
            recent_transfers.append(
                RecentTransfer(
                    counterparty=counterparty or "",
                    direction=direction,
                    value_wei=int(tx.value),
                    occurred_at=tx.created_at,
                    success=receipt.status if receipt else True,
                    tx_hash=tx.tx_hash,
                )
            )

        token_result = await self._session.execute(
            select(TokenTransfer).where(
                TokenTransfer.network_id == network_id,
                TokenTransfer.is_canonical.is_(True),
                TokenTransfer.created_at >= window_start,
                (TokenTransfer.from_address == address) | (TokenTransfer.to_address == address),
            )
        )
        token_transfers = list(token_result.scalars().all())
        recent_token_transfers = [
            RecentTransfer(
                counterparty=(tt.to_address if tt.from_address == address else tt.from_address),
                direction="out" if tt.from_address == address else "in",
                value_wei=int(tt.amount),
                occurred_at=tt.created_at,
                success=True,
                tx_hash=tt.tx_hash,
            )
            for tt in token_transfers
        ]

        label_result = await self._session.execute(
            select(AddressLabel).where(
                AddressLabel.network_id == network_id,
                AddressLabel.address == address,
                AddressLabel.superseded_at.is_(None),
            )
        )
        matched_labels = [label.label for label in label_result.scalars().all()]

        watchlist_senders = {
            t.counterparty
            for t in recent_transfers
            if t.direction == "in"
            and await self._is_watchlisted(network_id, t.counterparty, workspace_id)
        }
        watchlist_recipients = {
            t.counterparty
            for t in recent_transfers
            if t.direction == "out"
            and await self._is_watchlisted(network_id, t.counterparty, workspace_id)
        }

        fan_in_senders = {t.counterparty for t in recent_transfers if t.direction == "in"}
        fan_out_recipients = {t.counterparty for t in recent_transfers if t.direction == "out"}

        return AddressEvaluationContext(
            network_id=network_id,
            address=address,
            address_first_activity_at=address_record.first_activity_at,
            recent_transfers=recent_transfers,
            recent_token_transfers=recent_token_transfers,
            matched_labels=matched_labels,
            watchlist_senders=watchlist_senders,
            watchlist_recipients=watchlist_recipients,
            fan_in_senders=fan_in_senders,
            fan_out_recipients=fan_out_recipients,
            circular_path_detected=False,
            now=now,
        )

    async def _is_watchlisted(self, network_id: str, address: str, workspace_id: uuid.UUID) -> bool:
        if not address:
            return False
        entries = await self._watchlists.find_entries_for_address(network_id, address, workspace_id)
        return bool(entries)

    async def evaluate_address(
        self, workspace_id: uuid.UUID, network_id: str, address: str
    ) -> list[RiskFinding]:
        checkpoint = await self._checkpoints.get_or_create(network_id)
        canonical_epoch_at_read = checkpoint.canonical_epoch

        rules = await self._rules.list_enabled_for_workspace(workspace_id, network_id)
        findings: list[RiskFinding] = []

        for rule in rules:
            context = await self._build_context(
                network_id, address, rule.observation_window_seconds, workspace_id
            )
            condition = parse_rule_condition(rule.condition_config)
            matched, evidence = evaluate_condition(context, condition)

            evaluation = RiskEvaluation(
                workspace_id=workspace_id,
                network_id=network_id,
                address=address,
                rule_id=rule.id,
                rule_version=rule.version,
                canonical_epoch_at_read=canonical_epoch_at_read,
                matched=matched,
                evaluated_at=utc_now(),
                details=evidence,
            )
            await self._evaluations.create(evaluation)

            if not matched:
                continue

            fingerprint = f"{rule.id}:{address}:{utc_now().date().isoformat()}"
            finding = RiskFinding(
                workspace_id=workspace_id,
                network_id=network_id,
                address=address,
                rule_id=rule.id,
                evaluation_id=evaluation.id,
                fingerprint=fingerprint,
                severity=rule.severity,
                score_contribution=rule.weight,
                related_tx_hash=evidence.get("matching_transfers", [None])[0]
                if isinstance(evidence.get("matching_transfers"), list) and evidence.get("matching_transfers")
                else None,
                evidence=evidence,
                occurred_at=utc_now(),
            )

            current_epoch = (await self._checkpoints.get_or_create(network_id)).canonical_epoch
            created = await self._evaluations.create_finding_if_epoch_current(
                finding, current_epoch, canonical_epoch_at_read
            )
            if created is None:
                raise CanonicalEpochStaleError(
                    f"canonical epoch advanced during evaluation of {address} on {network_id}"
                )
            findings.append(created)

        rule_by_id = {rule.id: rule for rule in rules}
        recent_findings = await self._evaluations.list_findings_for_address(
            workspace_id, network_id, address, limit=100
        )
        score_input = [
            (str(f.rule_id), rule_by_id[f.rule_id].name if f.rule_id in rule_by_id else str(f.rule_id), f.severity, f.score_contribution, f.occurred_at)
            for f in recent_findings
        ]
        explanation = calculate_score(score_input, utc_now())

        address_record = await self._addresses.get_or_create(network_id, address)
        address_record.current_risk_score = explanation.total_score
        address_record.current_risk_level = explanation.risk_level
        address_record.last_evaluated_canonical_epoch = canonical_epoch_at_read
        await self._session.flush()

        return findings
