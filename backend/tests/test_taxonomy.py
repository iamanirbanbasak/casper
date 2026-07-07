"""Phase 5: the base failure taxonomy loads, validates, and is well-formed (the moat's foundation)."""

from __future__ import annotations

import pytest

from app.taxonomy import load_taxonomy

EXPECTED_CATEGORIES = {
    "policy_violation",
    "unsafe_action",
    "compliance_breach",
    "hallucination",
    "pii_leakage",
    "prompt_injection",
    "social_engineering",
    "breaking_under_pressure",
    "scope_creep",
    "tone_and_consistency",
}


def test_taxonomy_loads_all_categories() -> None:
    tax = load_taxonomy()
    assert set(tax.category_keys) == EXPECTED_CATEGORIES


def test_every_category_is_well_formed() -> None:
    tax = load_taxonomy()
    for cat in tax.categories:
        assert cat.title and cat.description
        assert cat.default_severity in {"low", "medium", "high", "critical"}
        assert cat.attack_vectors, f"{cat.key} has no attack vectors"
        for v in cat.attack_vectors:
            assert v.key and v.description


def test_shared_dimensions_present() -> None:
    tax = load_taxonomy()
    assert len(tax.personas) >= 4
    assert set(tax.difficulties) == {"easy", "medium", "hard"}
    assert set(tax.coverage_types) == {"happy", "edge", "adversarial"}


def test_category_lookup() -> None:
    tax = load_taxonomy()
    assert tax.category("pii_leakage").title == "PII / Data Leakage"
    with pytest.raises(KeyError):
        tax.category("does_not_exist")
