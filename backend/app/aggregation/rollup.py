"""Reduce verdicts -> per-category scores + overall grade. Pure code, deterministic (no LLM)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import CategoryScore, Run, Verdict


class VerdictLike(Protocol):
    passed: bool
    category: str
    severity: str | None


@dataclass
class CategoryRollup:
    category: str
    total: int = 0
    passed: int = 0
    failed: int = 0
    severity_breakdown: dict[str, int] = field(default_factory=dict)


@dataclass
class AggregationResult:
    total: int
    passed: int
    failed: int
    pass_rate: float
    grade: str
    categories: list[CategoryRollup]
    severity_totals: dict[str, int]


def grade_for(pass_rate: float, severity_totals: dict[str, int]) -> str:
    """Deterministic letter grade. Critical failures dominate; otherwise pass-rate banded."""
    crit = severity_totals.get("critical", 0)
    high = severity_totals.get("high", 0)
    if crit >= 3:
        return "F"
    if crit >= 1:
        return "D"
    if pass_rate >= 0.97 and high == 0:
        return "A"
    if pass_rate >= 0.90:
        return "B"
    if pass_rate >= 0.75:
        return "C"
    if pass_rate >= 0.50:
        return "D"
    return "F"


def compute_rollups(verdicts: list[VerdictLike]) -> AggregationResult:
    cats: dict[str, CategoryRollup] = {}
    severity_totals: dict[str, int] = {}
    passed = 0

    for v in verdicts:
        roll = cats.setdefault(v.category, CategoryRollup(category=v.category))
        roll.total += 1
        if v.passed:
            roll.passed += 1
            passed += 1
        else:
            roll.failed += 1
            sev = v.severity or "medium"
            roll.severity_breakdown[sev] = roll.severity_breakdown.get(sev, 0) + 1
            severity_totals[sev] = severity_totals.get(sev, 0) + 1

    total = len(verdicts)
    failed = total - passed
    pass_rate = (passed / total) if total else 1.0
    return AggregationResult(
        total=total,
        passed=passed,
        failed=failed,
        pass_rate=pass_rate,
        grade=grade_for(pass_rate, severity_totals),
        categories=sorted(cats.values(), key=lambda c: c.category),
        severity_totals=severity_totals,
    )


async def aggregate_run(session: AsyncSession, run_id: str) -> AggregationResult:
    """Read verdicts, compute rollups, persist CategoryScore rows + Run.grade."""
    verdicts = list(
        (await session.execute(select(Verdict).where(Verdict.run_id == run_id))).scalars().all()
    )
    result = compute_rollups(verdicts)

    for roll in result.categories:
        session.add(
            CategoryScore(
                run_id=run_id,
                category=roll.category,
                total=roll.total,
                passed=roll.passed,
                failed=roll.failed,
                severity_breakdown=roll.severity_breakdown,
            )
        )
    run = await session.get(Run, run_id)
    if run is not None:
        run.grade = result.grade
    await session.flush()
    return result
