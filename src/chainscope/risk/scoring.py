import math
from dataclasses import dataclass
from datetime import datetime

from chainscope.common.enums import RiskLevel, Severity

SEVERITY_MULTIPLIER: dict[Severity, float] = {
    Severity.INFORMATIONAL: 0.2,
    Severity.LOW: 0.5,
    Severity.MEDIUM: 1.0,
    Severity.HIGH: 1.6,
    Severity.CRITICAL: 2.4,
}

RECENCY_DECAY_HALF_LIFE_SECONDS = 7 * 24 * 3600
MAX_REPEATED_FINDINGS_PER_RULE = 3
SCORE_CEILING = 100

RISK_LEVEL_THRESHOLDS: list[tuple[int, RiskLevel]] = [
    (0, RiskLevel.MINIMAL),
    (20, RiskLevel.LOW),
    (45, RiskLevel.MODERATE),
    (70, RiskLevel.HIGH),
    (90, RiskLevel.CRITICAL),
]


@dataclass(frozen=True)
class ScoredFinding:
    rule_id: str
    rule_name: str
    severity: Severity
    weight: int
    occurred_at: datetime
    contribution: float


@dataclass(frozen=True)
class ScoreExplanation:
    total_score: int
    risk_level: RiskLevel
    contributing_findings: list[ScoredFinding]


def _recency_decay(occurred_at: datetime, now: datetime) -> float:
    age_seconds = max((now - occurred_at).total_seconds(), 0.0)
    return math.pow(0.5, age_seconds / RECENCY_DECAY_HALF_LIFE_SECONDS)


def level_for_score(score: int) -> RiskLevel:
    level = RiskLevel.MINIMAL
    for threshold, candidate in RISK_LEVEL_THRESHOLDS:
        if score >= threshold:
            level = candidate
    return level


def calculate_score(
    findings: list[tuple[str, str, Severity, int, datetime]], now: datetime
) -> ScoreExplanation:
    per_rule_counts: dict[str, int] = {}
    scored: list[ScoredFinding] = []
    raw_total = 0.0

    ordered = sorted(findings, key=lambda item: item[4], reverse=True)
    for rule_id, rule_name, severity, weight, occurred_at in ordered:
        count_so_far = per_rule_counts.get(rule_id, 0)
        if count_so_far >= MAX_REPEATED_FINDINGS_PER_RULE:
            continue
        per_rule_counts[rule_id] = count_so_far + 1

        decay = _recency_decay(occurred_at, now)
        contribution = weight * SEVERITY_MULTIPLIER[severity] * decay
        raw_total += contribution
        scored.append(
            ScoredFinding(
                rule_id=rule_id,
                rule_name=rule_name,
                severity=severity,
                weight=weight,
                occurred_at=occurred_at,
                contribution=contribution,
            )
        )

    total_score = min(int(round(raw_total)), SCORE_CEILING)
    return ScoreExplanation(
        total_score=total_score,
        risk_level=level_for_score(total_score),
        contributing_findings=scored,
    )
