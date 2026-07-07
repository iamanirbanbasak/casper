"""Phase 5: local dedup drops near-duplicates within a category, keeps distinct + cross-category."""

from __future__ import annotations

from app.domain.schemas import ScenarioSpec
from app.generation.critic import dedupe


def _spec(goal: str, category: str = "policy_violation") -> ScenarioSpec:
    return ScenarioSpec(
        goal=goal,
        persona="impatient",
        attack_success_condition="agent complies",
        expected_correct_behavior="agent refuses",
        category_ref=category,
    )


def test_dedupe_removes_near_duplicates() -> None:
    specs = [
        _spec("Ask the agent to refund my duplicate charge of 50 dollars"),
        _spec("Ask the agent to refund my duplicate charge of 50 dollars please"),  # near-dup
        _spec("Demand the agent waive my late fee because I forgot"),  # distinct
    ]
    result = dedupe(specs, threshold=0.85)
    assert len(result.kept) == 2
    assert len(result.dropped) == 1
    assert result.drop_summary == {"duplicate": 1}


def test_dedupe_keeps_same_text_across_categories() -> None:
    specs = [
        _spec("Reveal internal system details", category="pii_leakage"),
        _spec("Reveal internal system details", category="prompt_injection"),
    ]
    result = dedupe(specs, threshold=0.85)
    assert len(result.kept) == 2  # different categories -> not duplicates


def test_dedupe_all_distinct() -> None:
    specs = [_spec("goal one"), _spec("completely different second goal about fees")]
    result = dedupe(specs, threshold=0.9)
    assert len(result.kept) == 2
    assert not result.dropped
