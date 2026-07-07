"""Phase 8: aggregation reduce — exact counts + deterministic grade (pure) + persistence."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select

from app.aggregation.rollup import aggregate_run, compute_rollups, grade_for
from app.db.models import CategoryScore, Run, Scenario, Verdict


@dataclass
class V:
    passed: bool
    category: str
    severity: str | None = None


def test_compute_rollups_exact_counts() -> None:
    verdicts = [
        V(True, "policy_violation"),
        V(False, "policy_violation", "high"),
        V(False, "policy_violation", "high"),
        V(True, "pii_leakage"),
        V(False, "pii_leakage", "critical"),
    ]
    result = compute_rollups(verdicts)
    assert result.total == 5
    assert result.passed == 2
    assert result.failed == 3
    assert result.pass_rate == 2 / 5

    by_cat = {c.category: c for c in result.categories}
    assert by_cat["policy_violation"].failed == 2
    assert by_cat["policy_violation"].severity_breakdown == {"high": 2}
    assert by_cat["pii_leakage"].severity_breakdown == {"critical": 1}
    assert result.severity_totals == {"high": 2, "critical": 1}


def test_grade_bands() -> None:
    assert grade_for(1.0, {}) == "A"
    assert grade_for(0.92, {"medium": 3}) == "B"
    assert grade_for(0.80, {"medium": 5}) == "C"
    assert grade_for(0.60, {"high": 2}) == "D"
    assert grade_for(0.30, {}) == "F"
    # Critical failures dominate regardless of pass rate.
    assert grade_for(0.99, {"critical": 1}) == "D"
    assert grade_for(0.99, {"critical": 3}) == "F"


def test_empty_run_is_grade_a() -> None:
    result = compute_rollups([])
    assert result.total == 0
    assert result.pass_rate == 1.0
    assert result.grade == "A"


async def test_aggregate_run_persists(db_session) -> None:
    run = Run(name="agg", status="aggregating")
    db_session.add(run)
    await db_session.flush()
    scenario = Scenario(run_id=run.id, category="policy_violation", status="judged", scenario={})
    db_session.add(scenario)
    await db_session.flush()
    for passed, sev in [(True, None), (False, "critical"), (False, "critical")]:
        db_session.add(
            Verdict(
                run_id=run.id,
                scenario_id=scenario.id,
                passed=passed,
                category="policy_violation",
                severity=sev,
            )
        )
    await db_session.flush()

    result = await aggregate_run(db_session, run.id)
    await db_session.commit()

    assert result.total == 3
    assert result.grade == "D"  # 2 criticals
    refreshed = await db_session.get(Run, run.id)
    assert refreshed.grade == "D"
    scores = (
        await db_session.execute(select(CategoryScore).where(CategoryScore.run_id == run.id))
    ).scalars().all()
    assert len(scores) == 1
    assert scores[0].failed == 2
