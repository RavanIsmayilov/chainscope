import uuid

from sqlalchemy import select

from chainscope.models.risk import RiskEvaluation, RiskFinding, RiskRule
from chainscope.repositories.base import BaseRepository


class RiskRuleRepository(BaseRepository):
    async def get(self, workspace_id: uuid.UUID, rule_id: uuid.UUID) -> RiskRule | None:
        result = await self._session.execute(
            select(RiskRule).where(RiskRule.id == rule_id, RiskRule.workspace_id == workspace_id)
        )
        return result.scalar_one_or_none()

    async def list_enabled_for_workspace(
        self, workspace_id: uuid.UUID, network_id: str | None
    ) -> list[RiskRule]:
        conditions = [RiskRule.workspace_id == workspace_id, RiskRule.enabled.is_(True)]
        if network_id is not None:
            conditions.append(
                (RiskRule.network_scope.is_(None)) | (RiskRule.network_scope == network_id)
            )
        result = await self._session.execute(select(RiskRule).where(*conditions))
        return list(result.scalars().all())

    async def list_for_workspace(self, workspace_id: uuid.UUID) -> list[RiskRule]:
        result = await self._session.execute(
            select(RiskRule).where(RiskRule.workspace_id == workspace_id)
        )
        return list(result.scalars().all())

    async def create(self, rule: RiskRule) -> RiskRule:
        self._session.add(rule)
        await self._session.flush()
        return rule


class RiskEvaluationRepository(BaseRepository):
    async def create(self, evaluation: RiskEvaluation) -> RiskEvaluation:
        self._session.add(evaluation)
        await self._session.flush()
        return evaluation

    async def create_finding_if_epoch_current(
        self, finding: RiskFinding, current_canonical_epoch: int, epoch_at_read: int
    ) -> RiskFinding | None:
        if current_canonical_epoch != epoch_at_read:
            return None
        self._session.add(finding)
        await self._session.flush()
        return finding

    async def finding_exists(
        self, workspace_id: uuid.UUID, rule_id: uuid.UUID, address: str, fingerprint: str
    ) -> bool:
        result = await self._session.execute(
            select(RiskFinding.id).where(
                RiskFinding.workspace_id == workspace_id,
                RiskFinding.rule_id == rule_id,
                RiskFinding.address == address,
                RiskFinding.fingerprint == fingerprint,
            )
        )
        return result.first() is not None

    async def list_findings_for_address(
        self, workspace_id: uuid.UUID, network_id: str, address: str, limit: int
    ) -> list[RiskFinding]:
        result = await self._session.execute(
            select(RiskFinding)
            .where(
                RiskFinding.workspace_id == workspace_id,
                RiskFinding.network_id == network_id,
                RiskFinding.address == address,
            )
            .order_by(RiskFinding.occurred_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_findings_by_severity(self, workspace_id: uuid.UUID) -> list[RiskFinding]:
        result = await self._session.execute(
            select(RiskFinding).where(RiskFinding.workspace_id == workspace_id)
        )
        return list(result.scalars().all())
