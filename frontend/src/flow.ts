import type { Graph, GraphEdge, RiskLevel } from "./types";

export interface FlowNode {
  id: string;
  /** Addresses behind this node. More than one when small wallets are grouped. */
  members: string[];
  label: string | null;
  risk: RiskLevel;
  watched: boolean;
  x: number;
  y: number;
  r: number;
}

export interface FlowEdge {
  id: string;
  source: string;
  target: string;
  value: bigint;
  count: number;
  token: boolean;
  width: number;
  kind: "plain" | "watched" | "circular";
}

export interface Flow {
  nodes: FlowNode[];
  edges: FlowEdge[];
}

interface Options {
  center: string;
  watched?: ReadonlySet<string>;
  /** Addresses of a circular transfer, starting with the centre. */
  circle?: string[];
  /** Column size after which the smallest wallets become one node. */
  maxPerColumn?: number;
  width: number;
  height: number;
}

const RISK_ORDER: RiskLevel[] = ["minimal", "low", "moderate", "high", "critical"];

function distances(from: Iterable<string>, next: Map<string, Set<string>>): Map<string, number> {
  const result = new Map<string, number>();
  let frontier = [...from];
  for (const id of frontier) result.set(id, 0);
  for (let step = 1; frontier.length; step++) {
    const found: string[] = [];
    for (const id of frontier) {
      for (const other of next.get(id) ?? []) {
        if (!result.has(other)) {
          result.set(other, step);
          found.push(other);
        }
      }
    }
    frontier = found;
  }
  return result;
}

function adjacency(edges: GraphEdge[]) {
  const out = new Map<string, Set<string>>();
  const into = new Map<string, Set<string>>();
  const add = (map: Map<string, Set<string>>, key: string, value: string) => {
    const set = map.get(key);
    if (set) set.add(value);
    else map.set(key, new Set([value]));
  };
  for (const { source, target } of edges) {
    if (source === target) continue;
    add(out, source, target);
    add(into, target, source);
  }
  return { out, into };
}

/** Column of every address: money flows from negative columns, through 0, to positive ones. */
export function columns(graph: Graph, center: string, circle: string[] = []): Map<string, number> {
  const { out, into } = adjacency(graph.edges);
  const down = distances([center], out);
  const up = distances([center], into);
  const column = new Map<string, number>([[center, 0]]);

  for (const { address } of graph.nodes) {
    if (address === center) continue;
    const d = down.get(address) ?? Infinity;
    const u = up.get(address) ?? Infinity;
    if (d === u && d !== Infinity) {
      // Money goes both ways. The side with more links gives shorter lines.
      const pays = out.get(address)?.size ?? 0;
      const isPaid = into.get(address)?.size ?? 0;
      column.set(address, pays > isPaid ? -u : d);
    } else if (d < u) {
      column.set(address, d);
    } else if (u !== Infinity) {
      column.set(address, -u);
    } else {
      column.set(address, 1);
    }
  }

  // A wallet that funds its own neighbours belongs one column further out.
  const inCircle = new Set(circle);
  for (let pass = 0; pass < 3; pass++) {
    for (const { source, target } of graph.edges) {
      const a = column.get(source);
      const b = column.get(target);
      if (a === undefined || a !== b || a === 0 || source === target) continue;
      if (out.get(target)?.has(source) || inCircle.has(source) || inCircle.has(target)) continue;
      if (a < 0) column.set(source, a - 1);
      else column.set(target, a + 1);
    }
  }

  // The way out of a circle goes right, and its last wallet sits under the centre.
  circle.forEach((address, i) => {
    if (i > 0 && column.has(address)) column.set(address, i === circle.length - 1 ? 0 : Math.min(i, 2));
  });
  return column;
}

/** Addresses on any way from a watched wallet to the centre. */
export function watchedTrail(graph: Graph, center: string, watched: ReadonlySet<string>): Set<string> {
  const { out, into } = adjacency(graph.edges);
  const starts = graph.nodes.map((n) => n.address).filter((a) => watched.has(a) && a !== center);
  // Past the centre the money is no longer on its way there.
  out.delete(center);
  const reached = distances(starts, out);
  const reaches = distances([center], into);
  return new Set([...reached.keys()].filter((address) => reaches.has(address)));
}

export function layoutFlow(graph: Graph, options: Options): Flow {
  const { center, watched = new Set<string>(), circle = [], maxPerColumn = 7, width, height } = options;
  const column = columns(graph, center, circle);
  const trail = watchedTrail(graph, center, watched);

  const volume = new Map<string, bigint>();
  for (const edge of graph.edges) {
    if (edge.asset_key !== "native") continue;
    for (const id of [edge.source, edge.target]) {
      volume.set(id, (volume.get(id) ?? 0n) + BigInt(edge.total_value));
    }
  }
  const volumeOf = (id: string) => volume.get(id) ?? 0n;
  const byAddress = new Map(graph.nodes.map((n) => [n.address, n]));

  const groups = new Map<number, string[][]>();
  for (const address of byAddress.keys()) {
    const key = column.get(address)!;
    groups.set(key, [...(groups.get(key) ?? []), [address]]);
  }

  const important = (id: string) =>
    id === center ||
    trail.has(id) ||
    watched.has(id) ||
    circle.includes(id) ||
    !!byAddress.get(id)?.labels.length;
  for (const [key, members] of groups) {
    if (members.length <= maxPerColumn) continue;
    const ranked = members
      .map(([id]) => id!)
      .sort((a, b) => Number(important(b)) - Number(important(a)) || (volumeOf(b) > volumeOf(a) ? 1 : -1));
    const keep = Math.max(maxPerColumn - 1, ranked.filter(important).length);
    const rest = ranked.slice(keep);
    groups.set(key, [...ranked.slice(0, keep).map((id) => [id]), ...(rest.length ? [rest] : [])]);
  }

  const nodeOf = new Map<string, string>();
  for (const members of groups.values()) {
    for (const group of members) {
      const id = group.length === 1 ? group[0]! : `group:${group[0]}`;
      for (const address of group) nodeOf.set(address, id);
    }
  }

  const inCircle = (source: string, target: string) => {
    const at = circle.indexOf(source);
    return at >= 0 && circle[(at + 1) % circle.length] === target;
  };
  const merged = new Map<string, FlowEdge>();
  for (const edge of graph.edges) {
    const source = nodeOf.get(edge.source);
    const target = nodeOf.get(edge.target);
    if (!source || !target || source === target) continue;
    const token = edge.asset_key !== "native";
    const id = `${source}>${target}>${token ? "token" : "native"}`;
    const existing = merged.get(id);
    if (existing) {
      existing.value += BigInt(edge.total_value);
      existing.count += edge.transaction_count;
      continue;
    }
    const onTrail = trail.has(edge.source) && trail.has(edge.target) && edge.source !== center;
    merged.set(id, {
      id,
      source,
      target,
      value: BigInt(edge.total_value),
      count: edge.transaction_count,
      token,
      width: 1.25,
      kind: inCircle(edge.source, edge.target) ? "circular" : onTrail ? "watched" : "plain",
    });
  }
  const edges = [...merged.values()];
  const share = (value: bigint, max: bigint) => (max > 0n ? Math.sqrt(Number(value) / Number(max)) : 0);
  const maxEdge = edges.reduce((max, e) => (!e.token && e.value > max ? e.value : max), 0n);
  for (const edge of edges) if (!edge.token) edge.width = 1.25 + 5.75 * share(edge.value, maxEdge);

  const maxVolume = [...volume].reduce((max, [id, v]) => (id !== center && v > max ? v : max), 0n);
  const keys = [...groups.keys()].sort((a, b) => a - b);
  const padX = 90;
  const xOf = (key: number) =>
    keys.length === 1 ? width / 2 : padX + (keys.indexOf(key) * (width - 2 * padX)) / (keys.length - 1);

  const placed = new Map<string, FlowNode>();
  // From the centre outwards, so that every column can follow the one before it.
  for (const key of [...keys].sort((a, b) => Math.abs(a) - Math.abs(b))) {
    const members = groups.get(key)!.map((group) => {
      const id = nodeOf.get(group[0]!)!;
      const linked = edges
        .filter((e) => e.source === id || e.target === id)
        .map((e) => placed.get(e.source === id ? e.target : e.source)?.y)
        .filter((y): y is number => y !== undefined);
      const pull = linked.length ? linked.reduce((a, b) => a + b, 0) / linked.length : height / 2;
      return { id, group, pull: circle.includes(id) && id !== center ? Infinity : pull };
    });
    members.sort((a, b) => (a.id === center ? -1 : b.id === center ? 1 : a.pull - b.pull));

    members.forEach(({ id, group }, i) => {
      const nodes = group.map((address) => byAddress.get(address)!);
      const single = group.length === 1;
      const spread = Math.min(height - 110, members.length * 130);
      const offset = members.length === 1 ? 0 : (i / (members.length - 1) - 0.5) * spread;
      placed.set(id, {
        id,
        members: group,
        label: single ? (nodes[0]!.labels[0] ?? null) : `${group.length} smaller wallets`,
        risk: nodes.reduce<RiskLevel>((worst, n) => {
          const level = n.risk_level ?? "minimal";
          return RISK_ORDER.indexOf(level) > RISK_ORDER.indexOf(worst) ? level : worst;
        }, "minimal"),
        watched: single && watched.has(id),
        // Neighbours in a full column step aside, so that their labels stay apart.
        x: xOf(key) + (key !== 0 && members.length > 4 ? (i % 2 ? 26 : -26) : 0),
        y:
          key === 0
            ? i === 0
              ? height * 0.46
              : height * (0.46 + (0.42 * i) / (members.length - 1))
            : height * 0.48 + offset,
        r:
          id === center
            ? 34
            : 12 +
              14 *
                share(
                  group.reduce((sum, a) => sum + volumeOf(a), 0n),
                  maxVolume,
                ),
      });
    });
  }
  return { nodes: [...placed.values()], edges };
}
