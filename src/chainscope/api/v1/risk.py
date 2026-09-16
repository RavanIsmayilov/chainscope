import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.enums import WorkspaceRole
from chainscope.common.types import normalize_address
from chainscope.models.risk import RiskRule
from chainscope.repositories.risk import RiskEvaluationRepository, RiskRuleRepository
from chainscope.schemas.risk import RiskFindingResponse, RiskRuleCreateRequest, RiskRuleResponse
from chainscope.security.dependencies import (
    WorkspaceContext,
    get_db_session,
    get_workspace_context,
    require_role,
)
from chainscope.services.audit_service import AuditService

router = APIRouter(prefix="/risk", tags=["risk"])


@router.post("/rules", response_model=RiskRuleResponse)
async def create_rule(
    body: RiskRuleCreateRequest,
    context: WorkspaceContext = Depends(require_role(WorkspaceRole.ANALYST)),
    session: AsyncSession = Depends(get_db_session),
) -> RiskRuleResponse:
    repository = RiskRuleRepository(session)
    rule = RiskRule(
        workspace_id=context.workspace_id,
        name=body.name,
        description=body.description,
        category=body.category,
        severity=body.severity,
        weight=body.weight,
        network_scope=body.network_scope,
        condition_config=body.condition_config,
        observation_window_seconds=body.observation_window_seconds,
        cooldown_seconds=body.cooldown_seconds,
        created_by_user_id=context.user.id,
    )
    created = await repository.create(rule)
    await AuditService(session).record(
        context.workspace_id, context.user.id, "risk_rule.create", "risk_rule", str(created.id)
    )
    return RiskRuleResponse.model_validate(created)


@router.get("/rules", response_model=list[RiskRuleResponse])
async def list_rules(
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> list[RiskRuleResponse]:
    repository = RiskRuleRepository(session)
    rules = await repository.list_for_workspace(context.workspace_id)
    return [RiskRuleResponse.model_validate(r) for r in rules]


@router.get("/findings/{network_id}/{address}", response_model=list[RiskFindingResponse])
async def list_findings(
    network_id: str,
    address: str,
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> list[RiskFindingResponse]:
    repository = RiskEvaluationRepository(session)
    findings = await repository.list_findings_for_address(
        context.workspace_id, network_id, normalize_address(address), limit=100
    )
    return [RiskFindingResponse.model_validate(f) for f in findings]
