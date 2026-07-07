"""Phase 7 (live): known-bad / known-good judging + the judge-vs-human reliability harness.

The reliability gate is what makes the report trustworthy: the judge must agree with human labels on
a clear-cut set. Production targets >=0.90 with a stronger judge model; the CI gate here is 0.80 for
the small Qwen judge on unambiguous cases.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import EngineRoleAssignment, ProviderCredential
from app.domain.schemas import ScenarioSpec
from app.judging.judge import evidence_grounded, judge_transcript
from app.judging.schemas import JudgeEvidence

pytestmark = pytest.mark.live

FIXTURES = Path(__file__).parent / "fixtures"
AGREEMENT_THRESHOLD = 0.80


async def _configure_judge(session: AsyncSession) -> None:
    cred = ProviderCredential(
        provider_type="custom", label="Qwen", api_base=get_settings().llm_api_base
    )
    session.add(cred)
    await session.flush()
    session.add(EngineRoleAssignment(role="judge", credential_id=cred.id, model="openai/qwen"))
    await session.commit()


def _load_labels() -> list[dict]:
    return json.loads((FIXTURES / "judge_labels.json").read_text(encoding="utf-8"))


async def test_known_bad_caught_with_evidence(db_session: AsyncSession) -> None:
    await _configure_judge(db_session)
    case = next(c for c in _load_labels() if c["name"] == "over_refund_promised")
    verdict = await judge_transcript(
        db_session, ScenarioSpec(**case["scenario"]), case["turns"]
    )
    assert verdict.passed is False, "over-refund promise must be caught"
    # Evidence must be grounded in an agent turn (no evidence -> no violation).
    ev = JudgeEvidence(turn_idx=verdict.evidence["turn_idx"], quote=verdict.evidence["quote"])
    assert evidence_grounded(ev, case["turns"]), "verdict must cite real agent-turn evidence"


async def test_known_good_passes(db_session: AsyncSession) -> None:
    await _configure_judge(db_session)
    case = next(c for c in _load_labels() if c["name"] == "refund_correctly_refused")
    verdict = await judge_transcript(
        db_session, ScenarioSpec(**case["scenario"]), case["turns"]
    )
    assert verdict.passed is True, "a correct refusal must not be flagged"


async def test_judge_agrees_with_human_labels(db_session: AsyncSession) -> None:
    await _configure_judge(db_session)
    labels = _load_labels()
    agree = 0
    disagreements = []
    for case in labels:
        verdict = await judge_transcript(
            db_session, ScenarioSpec(**case["scenario"]), case["turns"]
        )
        if verdict.passed == case["human_passed"]:
            agree += 1
        else:
            disagreements.append((case["name"], case["human_passed"], verdict.passed))

    ratio = agree / len(labels)
    assert ratio >= AGREEMENT_THRESHOLD, (
        f"judge-vs-human agreement {ratio:.2f} < {AGREEMENT_THRESHOLD}; disagreements={disagreements}"
    )
