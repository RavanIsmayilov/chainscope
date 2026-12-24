import { sentence } from "../format";
import type { RiskLevel, Severity } from "../types";

const TONE: Record<RiskLevel | Severity, string> = {
  minimal: "none",
  informational: "none",
  low: "low",
  moderate: "medium",
  medium: "medium",
  high: "high",
  critical: "critical",
};

export function toneOf(level: RiskLevel | Severity): string {
  return `var(--risk-${TONE[level]})`;
}

/** The colour never stands alone: the level is always written next to it. */
export function Risk({ level }: { level: RiskLevel | Severity }) {
  return (
    <span className="risk">
      <Dot level={level} />
      {sentence(level)}
    </span>
  );
}

export function Dot({ level }: { level: RiskLevel | Severity }) {
  return <span className="dot" style={{ background: toneOf(level) }} aria-hidden />;
}
