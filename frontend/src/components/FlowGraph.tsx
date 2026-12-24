import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { layoutFlow, type FlowEdge, type FlowNode } from "../flow";
import { formatEther, sentence, shortHex } from "../format";
import type { Graph } from "../types";
import { Risk, toneOf } from "./Risk";

const WIDTH = 1150;
const HEIGHT = 640;

interface Props {
  graph: Graph;
  center: string;
  watched: ReadonlySet<string>;
  circle: string[];
  symbol: string;
}

function curve(a: FlowNode, b: FlowNode, width: number) {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const length = Math.hypot(dx, dy) || 1;
  const bend = Math.min(46, length * 0.13);
  const cx = (a.x + b.x) / 2 - (dy / length) * bend;
  const cy = (a.y + b.y) / 2 + (dx / length) * bend;
  const toward = (from: FlowNode, x: number, y: number, gap: number) => {
    const d = Math.hypot(x - from.x, y - from.y) || 1;
    return { x: from.x + ((x - from.x) / d) * gap, y: from.y + ((y - from.y) / d) * gap };
  };
  const head = 7 + width * 1.3;
  const start = toward(a, cx, cy, a.r + 3);
  const tip = toward(b, cx, cy, b.r + 5);
  const end = toward(b, cx, cy, b.r + 5 + head * 0.8);
  const ux = (tip.x - end.x) / (head * 0.8);
  const uy = (tip.y - end.y) / (head * 0.8);
  const half = head * 0.5;
  return {
    line: `M${start.x},${start.y}Q${cx},${cy} ${end.x},${end.y}`,
    arrow: `M${tip.x},${tip.y}L${tip.x - ux * head - uy * half},${tip.y - uy * head + ux * half}L${tip.x - ux * head + uy * half},${tip.y - uy * head - ux * half}z`,
    middle: { x: (a.x + b.x + 2 * cx) / 4, y: (a.y + b.y + 2 * cy) / 4 },
  };
}

export function FlowGraph({ graph, center, watched, circle, symbol }: Props) {
  const navigate = useNavigate();
  const [expanded, setExpanded] = useState(false);
  const [hover, setHover] = useState<string | null>(null);
  const flow = useMemo(
    () =>
      layoutFlow(graph, {
        center,
        watched,
        circle,
        maxPerColumn: expanded ? 14 : 7,
        width: WIDTH,
        height: HEIGHT,
      }),
    [graph, center, watched, circle, expanded],
  );
  const scroller = useRef<HTMLDivElement>(null);
  const centerX = flow.nodes.find((n) => n.id === center)?.x ?? WIDTH / 2;
  useEffect(() => {
    // On a narrow screen the graph scrolls, and the address itself should be in view.
    const box = scroller.current;
    if (box) box.scrollLeft = (centerX / WIDTH) * box.scrollWidth - box.clientWidth / 2;
  }, [centerX]);

  const byId = new Map(flow.nodes.map((n) => [n.id, n]));
  const touches = (edge: FlowEdge) => hover === edge.id || hover === edge.source || hover === edge.target;
  const describe = (edge: FlowEdge) =>
    edge.token
      ? `${edge.count} token ${edge.count === 1 ? "transfer" : "transfers"}`
      : formatEther(edge.value.toString(), symbol);
  const open = (node: FlowNode) =>
    node.members.length > 1 ? setExpanded(true) : navigate(`/address/${node.id}`);

  // Coloured lines last, so that nothing covers them.
  const edges = [...flow.edges].sort((a, b) => Number(a.kind !== "plain") - Number(b.kind !== "plain"));

  return (
    <div>
      <div className="flow" ref={scroller}>
        <svg
          viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
          role="group"
          aria-label="Funds sent between addresses, from left to right"
        >
          {edges.map((edge) => {
            const path = curve(byId.get(edge.source)!, byId.get(edge.target)!, edge.width);
            return (
              <g
                key={edge.id}
                className={`edge ${edge.kind} ${edge.token ? "token" : ""} ${hover && !touches(edge) ? "dim" : ""}`}
                onMouseEnter={() => setHover(edge.id)}
                onMouseLeave={() => setHover(null)}
              >
                <path d={path.line} strokeWidth={14} className="hit" />
                <path d={path.line} strokeWidth={edge.width} className="line" />
                <path d={path.arrow} className="arrow" />
              </g>
            );
          })}
          {flow.nodes.map((node) => {
            const isCenter = node.id === center;
            const title = node.label ?? shortHex(node.id);
            const near =
              !hover ||
              hover === node.id ||
              edges.some((e) => touches(e) && (e.source === node.id || e.target === node.id));
            return (
              <g
                key={node.id}
                transform={`translate(${node.x},${node.y})`}
                className={`node ${isCenter ? "center" : ""} ${near ? "" : "dim"}`}
                role={isCenter ? "img" : "link"}
                tabIndex={isCenter ? undefined : 0}
                aria-label={`${title}, ${sentence(node.risk)} risk${node.watched ? ", on a watchlist" : ""}`}
                onClick={isCenter ? undefined : () => open(node)}
                onKeyDown={(e) => {
                  if (!isCenter && e.key === "Enter") open(node);
                }}
                onMouseEnter={() => setHover(node.id)}
                onMouseLeave={() => setHover(null)}
                onFocus={() => setHover(node.id)}
                onBlur={() => setHover(null)}
              >
                {isCenter && <circle r={node.r + 7} className="ring" />}
                <circle
                  r={node.r}
                  style={{ stroke: toneOf(node.risk), fill: isCenter ? toneOf(node.risk) : undefined }}
                  strokeDasharray={node.members.length > 1 ? "3 4" : undefined}
                />
                {node.watched && !isCenter && <circle r={4.5} className="watched" />}
                <text y={node.r + (isCenter ? 27 : 19)} className={node.label ? "named" : undefined}>
                  {title}
                </text>
                {node.label && node.members.length === 1 && (
                  <text y={node.r + (isCenter ? 45 : 36)}>{shortHex(node.id)}</text>
                )}
              </g>
            );
          })}
          {edges.filter(touches).map((edge) => {
            const { middle } = curve(byId.get(edge.source)!, byId.get(edge.target)!, edge.width);
            return (
              <text key={edge.id} x={middle.x} y={middle.y} className="amount">
                {describe(edge)}
              </text>
            );
          })}
        </svg>
      </div>
      <ul className="legend">
        <li>
          <Risk level="minimal" />
        </li>
        <li>
          <Risk level="low" />
        </li>
        <li>
          <Risk level="moderate" />
        </li>
        <li>
          <Risk level="high" />
        </li>
        <li>
          <Risk level="critical" />
        </li>
        {flow.nodes.some((n) => n.watched) && (
          <li>
            <span className="mark-watched" aria-hidden /> On a watchlist
          </li>
        )}
        {edges.some((e) => e.kind === "watched") && (
          <li>
            <span className="mark-line watched" aria-hidden /> From a watched address
          </li>
        )}
        {edges.some((e) => e.kind === "circular") && (
          <li>
            <span className="mark-line circular" aria-hidden /> Circular transfer
          </li>
        )}
      </ul>
    </div>
  );
}
