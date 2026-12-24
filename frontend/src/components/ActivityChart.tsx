import { useState } from "react";
import { formatEther } from "../format";
import type { Summary } from "../types";

interface Props {
  buckets: Summary["activity"];
  hourly: boolean;
  /** Number of hours or days on the axis, so that quiet times show as gaps. */
  slots: number;
}

const HOUR = 3_600_000;
const W = 1240;
const H = 230;
const BASE = H - 26;

export function fillSlots(buckets: Summary["activity"], hourly: boolean, slots: number, now = Date.now()) {
  const step = hourly ? HOUR : 24 * HOUR;
  const last = Math.floor(now / step) * step;
  const byStart = new Map(buckets.map((b) => [Date.parse(b.start), b]));
  return Array.from({ length: slots }, (_, i) => {
    const start = last - (slots - 1 - i) * step;
    const bucket = byStart.get(start);
    return { start, count: bucket?.transaction_count ?? 0, value: bucket?.native_value ?? "0" };
  });
}

export function ActivityChart({ buckets, hourly, slots }: Props) {
  const [active, setActive] = useState<number | null>(null);
  const data = fillSlots(buckets, hourly, slots);
  const max = Math.max(4, ...data.map((d) => d.count));
  const slot = W / slots;
  const bar = Math.min(40, slot - 2);
  const name = (start: number) =>
    new Date(start).toLocaleString(
      "en-GB",
      hourly
        ? { hour: "2-digit", minute: "2-digit", timeZone: "UTC" }
        : { day: "numeric", month: "short", timeZone: "UTC" },
    );
  const labelEvery = Math.ceil(slots / 7);
  const shown = active === null ? null : data[active]!;

  return (
    <figure className="chart">
      <figcaption>
        {shown
          ? `${name(shown.start)}: ${shown.count} transactions, ${formatEther(shown.value)}`
          : `Transactions per ${hourly ? "hour" : "day"}, UTC`}
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} aria-hidden onMouseLeave={() => setActive(null)}>
        {[0.5, 1].map((part) => (
          <g key={part}>
            <line
              x1={0}
              x2={W}
              y1={BASE - part * (BASE - 18)}
              y2={BASE - part * (BASE - 18)}
              className="grid"
            />
            <text x={0} y={BASE - part * (BASE - 18) - 5}>
              {Math.round(max * part)}
            </text>
          </g>
        ))}
        {data.map((d, i) => {
          const height = (d.count / max) * (BASE - 18);
          const r = Math.min(3, height);
          const x = i * slot + (slot - bar) / 2;
          return (
            <g key={d.start} onMouseEnter={() => setActive(i)}>
              <rect x={i * slot} y={0} width={slot} height={BASE} fill="transparent" />
              <path
                className={active === i ? "bar on" : "bar"}
                d={`M${x},${BASE}v${-(height - r)}q0,${-r} ${r},${-r}h${bar - 2 * r}q${r},0 ${r},${r}v${height - r}z`}
              />
              {i % labelEvery === 0 && (
                <text x={i * slot + slot / 2} y={H - 6} textAnchor="middle">
                  {name(d.start)}
                </text>
              )}
            </g>
          );
        })}
        <line x1={0} x2={W} y1={BASE} y2={BASE} className="axis" />
      </svg>
      <details>
        <summary>Show as a table</summary>
        <table>
          <thead>
            <tr>
              <th>{hourly ? "Hour" : "Day"}</th>
              <th className="num">Transactions</th>
              <th className="num">Value</th>
            </tr>
          </thead>
          <tbody>
            {data
              .filter((d) => d.count > 0)
              .map((d) => (
                <tr key={d.start}>
                  <td>{name(d.start)}</td>
                  <td className="num">{d.count}</td>
                  <td className="num">{formatEther(d.value)}</td>
                </tr>
              ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
