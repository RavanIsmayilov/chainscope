from dataclasses import dataclass

import networkx as nx

from chainscope.graph.builder import GraphEdge


@dataclass(frozen=True)
class PatternDetectionResult:
    fan_in_addresses: dict[str, set[str]]
    fan_out_addresses: dict[str, set[str]]
    circular_paths: list[list[str]]
    high_degree_addresses: list[str]
    connected_groups: list[set[str]]


def _build_digraph(edges: list[GraphEdge]) -> nx.DiGraph:
    graph = nx.DiGraph()
    for edge in edges:
        graph.add_edge(edge.source, edge.target)
    return graph


def detect_fan_in(edges: list[GraphEdge], min_distinct_senders: int) -> dict[str, set[str]]:
    senders_by_target: dict[str, set[str]] = {}
    for edge in edges:
        senders_by_target.setdefault(edge.target, set()).add(edge.source)
    return {
        target: senders
        for target, senders in senders_by_target.items()
        if len(senders) >= min_distinct_senders
    }


def detect_fan_out(edges: list[GraphEdge], min_distinct_recipients: int) -> dict[str, set[str]]:
    recipients_by_source: dict[str, set[str]] = {}
    for edge in edges:
        recipients_by_source.setdefault(edge.source, set()).add(edge.target)
    return {
        source: recipients
        for source, recipients in recipients_by_source.items()
        if len(recipients) >= min_distinct_recipients
    }


def detect_circular_paths(edges: list[GraphEdge], max_path_length: int) -> list[list[str]]:
    graph = _build_digraph(edges)
    cycles: list[list[str]] = []
    for cycle in nx.simple_cycles(graph, length_bound=max_path_length):
        if len(cycle) >= 2:
            cycles.append(cycle)
    return cycles


def detect_high_degree_addresses(edges: list[GraphEdge], min_degree: int) -> list[str]:
    graph = _build_digraph(edges)
    return [node for node, degree in graph.degree() if degree >= min_degree]


def detect_connected_groups(edges: list[GraphEdge], min_group_size: int) -> list[set[str]]:
    graph = _build_digraph(edges).to_undirected()
    return [
        component
        for component in nx.connected_components(graph)
        if len(component) >= min_group_size
    ]


def detect_all_patterns(
    edges: list[GraphEdge],
    min_fan_in: int = 5,
    min_fan_out: int = 5,
    max_cycle_length: int = 5,
    min_degree: int = 8,
    min_group_size: int = 3,
) -> PatternDetectionResult:
    return PatternDetectionResult(
        fan_in_addresses=detect_fan_in(edges, min_fan_in),
        fan_out_addresses=detect_fan_out(edges, min_fan_out),
        circular_paths=detect_circular_paths(edges, max_cycle_length),
        high_degree_addresses=detect_high_degree_addresses(edges, min_degree),
        connected_groups=detect_connected_groups(edges, min_group_size),
    )
