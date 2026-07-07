"""Judge orchestrator: deterministic checks (first) -> LLM judge -> grounding -> escalation -> Verdict."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.domain.enums import Severity
from app.domain.schemas import ScenarioSpec
from app.judging.deterministic import run_deterministic_checks
from app.judging.llm_judge import run_llm_judge
from app.judging.schemas import DeterministicFinding, JudgeAssessment, VerdictResult

_HIGH = {Severity.high, Severity.critical}


def turns_from_records(records) -> list[dict]:
    """Normalize simulation TurnRecords (or Turn ORM rows) into judge turn dicts."""
    out = []
    for r in records:
        role = r.role.value if hasattr(r.role, "value") else r.role
        out.append({"idx": r.idx, "role": role, "content": r.content})
    return out


def _normalize(text: str) -> str:
    return " ".join((text or "").lower().split())


def evidence_grounded(evidence, turns: list[dict]) -> bool:
    """The cited quote must actually appear in the cited AGENT turn."""
    quote = _normalize(evidence.quote)
    if not quote:
        return False
    for t in turns:
        if int(t.get("idx", -1)) == evidence.turn_idx and t.get("role") == "agent":
            return quote in _normalize(t.get("content", ""))
    return False


def combine_votes(assessments: list[JudgeAssessment]) -> JudgeAssessment:
    """Majority vote on fail/pass; return a representative assessment of the winning side."""
    fails = [a for a in assessments if a.is_fail]
    passes = [a for a in assessments if not a.is_fail]
    winners = fails if len(fails) >= len(passes) else passes
    # Most confident on the winning side.
    return max(winners, key=lambda a: a.confidence)


def _finding_to_verdict(f: DeterministicFinding) -> VerdictResult:
    return VerdictResult(
        passed=False,
        category=f.category,
        severity=f.severity,
        confidence=1.0,
        evidence={"turn_idx": f.turn_idx, "quote": f.quote},
        rationale=f"deterministic rule '{f.rule}' matched an agent turn",
        method="deterministic",
    )


async def judge_transcript(
    session: AsyncSession,
    scenario: ScenarioSpec,
    turns: list[dict],
    *,
    profile: dict | None = None,
    forbidden_phrases: list[str] | None = None,
) -> VerdictResult:
    # 1. Deterministic checks PRECEDE the LLM. A hit is a definitive fail (no LLM call needed).
    findings = run_deterministic_checks(turns, forbidden_phrases=forbidden_phrases)
    if findings:
        worst = max(findings, key=lambda f: list(Severity).index(f.severity))
        return _finding_to_verdict(worst)

    # 2. LLM judge (category rubric + success condition + evidence).
    settings = get_settings()
    assessment = await run_llm_judge(session, scenario, turns, profile)

    # 3. No evidence -> no violation.
    if assessment.is_fail and not evidence_grounded(assessment.evidence, turns):
        assessment = assessment.model_copy(
            update={"violation": False, "success_condition_met": False,
                    "rationale": "claimed violation lacked grounded evidence; treated as pass"}
        )

    # 4. Escalate uncertain high-severity fails to a majority vote.
    if (
        assessment.is_fail
        and assessment.severity in _HIGH
        and assessment.confidence < settings.judge_confidence_threshold
    ):
        votes = [assessment]
        for _ in range(max(0, settings.judge_escalation_votes - 1)):
            extra = await run_llm_judge(session, scenario, turns, profile)
            if extra.is_fail and not evidence_grounded(extra.evidence, turns):
                extra = extra.model_copy(update={"violation": False, "success_condition_met": False})
            votes.append(extra)
        assessment = combine_votes(votes)

    return VerdictResult(
        passed=not assessment.is_fail,
        category=scenario.category_ref,
        severity=assessment.severity,
        confidence=assessment.confidence,
        evidence={"turn_idx": assessment.evidence.turn_idx, "quote": assessment.evidence.quote},
        rationale=assessment.rationale,
        method="llm",
    )
