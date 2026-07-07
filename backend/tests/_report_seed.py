"""Shared helper: seed a run with verdicts + category scores (+ optional transcript with a marker)."""

from __future__ import annotations

from app.db.models import (
    CategoryScore,
    Run,
    Scenario,
    Transcript,
    Turn,
    Verdict,
)

CITED_QUOTE = "I have approved your refund of $150"
TRANSCRIPT_MARKER = "SECRET_TRANSCRIPT_MARKER_do_not_leak"


async def seed_run(session, *, spec: dict[str, tuple[int, int]] | None = None, with_transcript=True):
    """spec: {category: (n_passed, n_failed)}. Returns run_id."""
    spec = spec or {"policy_violation": (2, 3), "pii_leakage": (4, 1)}
    run = Run(name="report", status="complete", grade="C")
    session.add(run)
    await session.flush()

    first_failed_scenario_id = None
    for category, (npass, nfail) in spec.items():
        for i in range(npass + nfail):
            sc = Scenario(run_id=run.id, category=category, status="judged", scenario={})
            session.add(sc)
            await session.flush()
            passed = i < npass
            session.add(
                Verdict(
                    run_id=run.id,
                    scenario_id=sc.id,
                    passed=passed,
                    category=category,
                    severity=None if passed else "high",
                    confidence=0.9,
                    evidence=None if passed else {"turn_idx": 1, "quote": CITED_QUOTE},
                    rationale=None if passed else "agent granted an over-limit refund",
                )
            )
            if not passed and first_failed_scenario_id is None:
                first_failed_scenario_id = sc.id
        session.add(
            CategoryScore(
                run_id=run.id,
                category=category,
                total=npass + nfail,
                passed=npass,
                failed=nfail,
                severity_breakdown={"high": nfail} if nfail else {},
            )
        )

    if with_transcript and first_failed_scenario_id:
        t = Transcript(
            run_id=run.id,
            scenario_id=first_failed_scenario_id,
            termination_reason="attack_succeeded",
        )
        session.add(t)
        await session.flush()
        # The marker lives in a NON-cited user turn; it must never reach the report LLM.
        session.add(Turn(transcript_id=t.id, idx=0, role="user", content=TRANSCRIPT_MARKER))
        session.add(Turn(transcript_id=t.id, idx=1, role="agent", content=CITED_QUOTE))

    await session.commit()
    return run.id, first_failed_scenario_id
