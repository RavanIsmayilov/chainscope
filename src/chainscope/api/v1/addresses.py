from decimal import Decimal

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.enums import LabelSource
from chainscope.common.pagination import Page, PageParams
from chainscope.common.types import normalize_address
from chainscope.config import get_settings
from chainscope.graph.builder import GraphBuilder, GraphQuery
from chainscope.models.address import AddressLabel
from chainscope.repositories.address import AddressRepository
from chainscope.repositories.token import TokenRepository
from chainscope.schemas.address import (
    AddressLabelCreateRequest,
    AddressLabelResponse,
    AddressProfileResponse,
    RiskFindingSummary,
)
from chainscope.schemas.chain import TokenTransferResponse
from chainscope.schemas.graph import GraphEdgeResponse, GraphNodeResponse, GraphQueryRequest, GraphResponse
from chainscope.security.dependencies import WorkspaceContext, get_db_session, get_workspace_context
from chainscope.security.rate_limit import enforce_graph_rate_limit
from chainscope.services.address_profile_service import AddressProfileService

router = APIRouter(prefix="/addresses", tags=["addresses"])


@router.get("/{network_id}/{address}", response_model=AddressProfileResponse)
async def get_address_profile(
    network_id: str,
    address: str,
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> AddressProfileResponse:
    normalized = normalize_address(address)
    service = AddressProfileService(session)
    profile = await service.get_profile(context.workspace_id, network_id, normalized)
    record = profile.address
    return AddressProfileResponse(
        network_id=network_id,
        address=normalized,
        first_observed_block=record.first_observed_block,
        last_observed_block=record.last_observed_block,
        first_activity_at=record.first_activity_at,
        last_activity_at=record.last_activity_at,
        incoming_tx_count=record.incoming_tx_count,
        outgoing_tx_count=record.outgoing_tx_count,
        failed_tx_count=record.failed_tx_count,
        unique_counterparty_count=record.unique_counterparty_count,
        native_received=record.native_received,
        native_sent=record.native_sent,
        token_transfer_count=record.token_transfer_count,
        is_contract=record.is_contract,
        current_risk_score=record.current_risk_score,
        current_risk_level=record.current_risk_level,
        is_watchlisted=profile.is_watchlisted,
        labels=[AddressLabelResponse.model_validate(label) for label in profile.labels],
        recent_findings=[RiskFindingSummary.model_validate(f) for f in profile.recent_findings],
    )


@router.get("/{network_id}/{address}/activity", response_model=Page[TokenTransferResponse])
async def get_address_activity(
    network_id: str,
    address: str,
    page_params: PageParams = Depends(),
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> Page[TokenTransferResponse]:
    normalized = normalize_address(address)
    repository = TokenRepository(session)
    items, total = await repository.list_for_address(
        network_id, normalized, page_params.page_size, page_params.offset
    )
    return Page.build([TokenTransferResponse.model_validate(t) for t in items], total, page_params)


@router.post("/{network_id}/{address}/graph", response_model=GraphResponse)
async def get_address_graph(
    request: Request,
    network_id: str,
    address: str,
    body: GraphQueryRequest,
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> GraphResponse:
    enforce_graph_rate_limit(request)
    settings = get_settings()
    normalized = normalize_address(address)
    builder = GraphBuilder(session)
    query = GraphQuery(
        network_id=network_id,
        center_address=normalized,
        depth=min(body.depth, settings.graph_max_depth),
        max_nodes=settings.graph_max_nodes,
        max_edges=settings.graph_max_edges,
        include_native=body.include_native,
        include_tokens=body.include_tokens,
        direction=body.direction,
        min_transfer_value=Decimal(body.min_transfer_value),
        start_time=body.start_time,
        end_time=body.end_time,
        workspace_id=context.workspace_id,
    )
    nodes, edges = await builder.build(query)
    return GraphResponse(
        nodes=[GraphNodeResponse(address=n.address, labels=n.labels, risk_level=n.risk_level) for n in nodes],
        edges=[
            GraphEdgeResponse(
                source=e.source,
                target=e.target,
                asset_key=e.asset_key,
                total_value=e.total_value,
                transaction_count=e.transaction_count,
                first_interaction_at=e.first_interaction_at,
                last_interaction_at=e.last_interaction_at,
            )
            for e in edges
        ],
    )


@router.get("/{network_id}/{address}/labels", response_model=list[AddressLabelResponse])
async def list_address_labels(
    network_id: str,
    address: str,
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> list[AddressLabelResponse]:
    repository = AddressRepository(session)
    labels = await repository.list_labels(context.workspace_id, network_id, normalize_address(address))
    return [AddressLabelResponse.model_validate(label) for label in labels]


@router.post("/labels", response_model=AddressLabelResponse)
async def add_address_label(
    body: AddressLabelCreateRequest,
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> AddressLabelResponse:
    repository = AddressRepository(session)
    label = AddressLabel(
        workspace_id=context.workspace_id,
        network_id=body.network_id,
        address=normalize_address(body.address),
        label=body.label,
        source=LabelSource.MANUAL,
        confidence=body.confidence,
        created_by_user_id=context.user.id,
    )
    created = await repository.add_label(label)
    return AddressLabelResponse.model_validate(created)
