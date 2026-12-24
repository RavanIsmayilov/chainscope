import { describe, expect, it } from "vitest";
import { columns, layoutFlow, watchedTrail } from "./flow";
import type { Graph } from "./types";

const ETH = 10n ** 18n;

function graph(...links: [string, string, number?][]): Graph {
  const addresses = [...new Set(links.flatMap(([a, b]) => [a, b]))];
  return {
    nodes: addresses.map((address) => ({ address, labels: [], risk_level: null })),
    edges: links.map(([source, target, value = 1]) => ({
      source,
      target,
      asset_key: "native",
      total_value: (BigInt(value) * ETH).toString(),
      transaction_count: 1,
    })),
  };
}

const size = { width: 1000, height: 600 };

describe("columns", () => {
  it("puts senders left and recipients right of the address", () => {
    const result = columns(graph(["a", "b"], ["b", "me"], ["me", "c"]), "me");
    expect(Object.fromEntries(result)).toEqual({ me: 0, a: -2, b: -1, c: 1 });
  });

  it("moves a wallet that funds other senders one column out", () => {
    const result = columns(graph(["thief", "hop"], ["hop", "me"], ["thief", "me"]), "me");
    expect(result.get("thief")).toBe(-2);
    expect(result.get("hop")).toBe(-1);
  });

  it("ends when two wallets fund each other", () => {
    const result = columns(graph(["a", "b"], ["b", "a"], ["a", "me"], ["b", "me"]), "me");
    expect(result.get("a")).toBe(-1);
    expect(result.get("b")).toBe(-1);
  });
});

describe("watchedTrail", () => {
  it("keeps only the ways that lead from the watched wallet to the address", () => {
    const data = graph(["thief", "hop"], ["hop", "me"], ["thief", "other"], ["user", "me"], ["me", "out"]);
    expect(watchedTrail(data, "me", new Set(["thief"]))).toEqual(new Set(["thief", "hop", "me"]));
  });

  it("does not follow money that has already passed the address", () => {
    const data = graph(["thief", "me"], ["me", "shop"], ["shop", "me"]);
    expect(watchedTrail(data, "me", new Set(["thief"]))).toEqual(new Set(["thief", "me"]));
  });
});

describe("layoutFlow", () => {
  it("groups the smallest wallets of a full column and adds up their value", () => {
    const links = Array.from({ length: 10 }, (_, i): [string, string, number] => [`w${i}`, "me", i + 1]);
    const { nodes, edges } = layoutFlow(graph(...links), { center: "me", maxPerColumn: 4, ...size });
    const group = nodes.find((n) => n.members.length > 1)!;
    expect(nodes).toHaveLength(5);
    expect(group.members).toHaveLength(7);
    expect(edges.find((e) => e.source === group.id)!.value).toBe(28n * ETH);
  });

  it("marks the watched trail and the circle", () => {
    const data = graph(["thief", "me"], ["me", "x"], ["x", "y"], ["y", "me"], ["user", "me"]);
    const { edges } = layoutFlow(data, {
      center: "me",
      watched: new Set(["thief"]),
      circle: ["me", "x", "y"],
      ...size,
    });
    const kinds = Object.fromEntries(edges.map((e) => [`${e.source}-${e.target}`, e.kind]));
    expect(kinds).toEqual({
      "thief-me": "watched",
      "me-x": "circular",
      "x-y": "circular",
      "y-me": "circular",
      "user-me": "plain",
    });
  });

  it("keeps every node on the canvas", () => {
    const links = Array.from({ length: 30 }, (_, i): [string, string] => [`w${i}`, i % 2 ? "me" : "w1"]);
    for (const node of layoutFlow(graph(...links), { center: "me", ...size }).nodes) {
      expect(node.x - node.r).toBeGreaterThan(0);
      expect(node.x + node.r).toBeLessThan(size.width);
      expect(node.y - node.r).toBeGreaterThan(0);
      expect(node.y + node.r).toBeLessThan(size.height);
    }
  });
});
