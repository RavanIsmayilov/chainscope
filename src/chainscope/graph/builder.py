import uuid
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

import networkx as nx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.errors import GraphLimitExceededError
from chainscope.models.address import Address, AddressLabel
from chainscope.models.token import TokenTransfer
from chainscope.models.transaction import Transaction


@dataclass(frozen=True)
class GraphQuery:
    network_id: str
    center_address: str
    depth: int
    max_nodes: int
    max_edges: int
    include_native: bool = True
    include_tokens: bool = True
    direction: str = "both"
    min_transfer_value: Decimal = Decimal(0)
    start_time: datetime | None = None
    end_time: datetime | None = None
    workspace_id: uuid.UUID | None = None


@dataclass
class GraphNode:
    address: str
    labels: list[str] = field(default_factory=list)
    risk_level: str | None = None


@dataclass
class GraphEdge:
    source: str
    target: str
    asset_key: str
    total_value: Decimal
    transaction_count: int
    first_interaction_at: datetime | None
    last_interaction_at: datetime | None


class GraphBuilder:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _fetch_native_edges(self, query: GraphQuery, addresses: set[str]) -> list[GraphEdge]:
        conditions = [
            Transaction.network_id == query.network_id,
            Transaction.is_canonical.is_(True),
            Transaction.failed.is_(False),
            Transaction.value >= query.min_transfer_value,
        ]
        if query.start_time is not None:
            conditions.append(Transaction.occurred_at >= query.start_time)
        if query.end_time is not None:
            conditions.append(Transaction.occurred_at <= query.end_time)
        conditions.append(
            Transaction.from_address.in_(addresses) | Transaction.to_address.in_(addresses)
        )
        result = await self._session.execute(select(Transaction).where(*conditions).limit(5000))
        edges: dict[tuple[str, str], GraphEdge] = {}
        for tx in result.scalars().all():
            if tx.to_address is None:
                continue
            key = (tx.from_address, tx.to_address)
            existing = edges.get(key)
            if existing is None:
                edges[key] = GraphEdge(
                    source=tx.from_address,
                    target=tx.to_address,
                    asset_key="native",
                    total_value=Decimal(tx.value),
                    transaction_count=1,
                    first_interaction_at=tx.occurred_at,
                    last_interaction_at=tx.occurred_at,
                )
            else:
                existing.total_value += Decimal(tx.value)
                existing.transaction_count += 1
                existing.first_interaction_at = min(existing.first_interaction_at, tx.occurred_at)
                existing.last_interaction_at = max(existing.last_interaction_at, tx.occurred_at)
        return list(edges.values())

    async def _fetch_token_edges(self, query: GraphQuery, addresses: set[str]) -> list[GraphEdge]:
        conditions = [
            TokenTransfer.network_id == query.network_id,
            TokenTransfer.is_canonical.is_(True),
            TokenTransfer.amount >= query.min_transfer_value,
            TokenTransfer.from_address.in_(addresses) | TokenTransfer.to_address.in_(addresses),
        ]
        if query.start_time is not None:
            conditions.append(TokenTransfer.occurred_at >= query.start_time)
        if query.end_time is not None:
            conditions.append(TokenTransfer.occurred_at <= query.end_time)
        result = await self._session.execute(
            select(TokenTransfer).where(*conditions).limit(5000)
        )
        edges: dict[tuple[str, str, str], GraphEdge] = {}
        for transfer in result.scalars().all():
            key = (transfer.from_address, transfer.to_address, transfer.token_contract_address)
            existing = edges.get(key)
            if existing is None:
                edges[key] = GraphEdge(
                    source=transfer.from_address,
                    target=transfer.to_address,
                    asset_key=transfer.token_contract_address,
                    total_value=Decimal(transfer.amount),
                    transaction_count=1,
                    first_interaction_at=transfer.occurred_at,
                    last_interaction_at=transfer.occurred_at,
                )
            else:
                existing.total_value += Decimal(transfer.amount)
                existing.transaction_count += 1
                existing.first_interaction_at = min(existing.first_interaction_at, transfer.occurred_at)
                existing.last_interaction_at = max(existing.last_interaction_at, transfer.occurred_at)
        return list(edges.values())

    async def build(self, query: GraphQuery) -> tuple[list[GraphNode], list[GraphEdge]]:
        graph = nx.MultiDiGraph()
        graph.add_node(query.center_address)
        frontier = {query.center_address}
        visited = {query.center_address}
        # The next layer finds the edges between two layers again.
        all_edges: dict[tuple[str, str, str], GraphEdge] = {}

        for _ in range(query.depth):
            if not frontier:
                break
            layer_edges: list[GraphEdge] = []
            if query.include_native:
                layer_edges.extend(await self._fetch_native_edges(query, frontier))
            if query.include_tokens:
                layer_edges.extend(await self._fetch_token_edges(query, frontier))

            next_frontier: set[str] = set()
            for edge in layer_edges:
                if query.direction == "in" and edge.target not in frontier:
                    continue
                if query.direction == "out" and edge.source not in frontier:
                    continue
                all_edges[edge.source, edge.target, edge.asset_key] = edge
                graph.add_edge(edge.source, edge.target, key=edge.asset_key)
                for candidate in (edge.source, edge.target):
                    if candidate not in visited:
                        next_frontier.add(candidate)

                if graph.number_of_nodes() > query.max_nodes:
                    raise GraphLimitExceededError("graph node limit exceeded")
                if graph.number_of_edges() > query.max_edges:
                    raise GraphLimitExceededError("graph edge limit exceeded")

            visited |= next_frontier
            frontier = next_frontier

        nodes = await self._describe_nodes(query, list(graph.nodes))
        return nodes, list(all_edges.values())

    async def _describe_nodes(self, query: GraphQuery, addresses: list[str]) -> list[GraphNode]:
        levels = await self._session.execute(
            select(Address.address, Address.current_risk_level).where(
                Address.network_id == query.network_id, Address.address.in_(addresses)
            )
        )
        level_by_address = {address: level.value for address, level in levels.all()}

        labels_by_address: dict[str, list[str]] = {}
        if query.workspace_id is not None:
            labels = await self._session.execute(
                select(AddressLabel.address, AddressLabel.label).where(
                    AddressLabel.network_id == query.network_id,
                    AddressLabel.address.in_(addresses),
                    AddressLabel.superseded_at.is_(None),
                    (AddressLabel.workspace_id == query.workspace_id)
                    | (AddressLabel.workspace_id.is_(None)),
                )
            )
            for address, label in labels.all():
                labels_by_address.setdefault(address, []).append(label)

        return [
            GraphNode(address, labels_by_address.get(address, []), level_by_address.get(address))
            for address in addresses
        ]
