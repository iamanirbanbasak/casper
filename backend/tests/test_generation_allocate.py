"""Phase 5: deterministic allocation + YAML test-plan roundtrip."""

from __future__ import annotations

from app.generation.allocate import (
    allocate_counts,
    build_test_plan_yaml,
    category_totals,
    parse_test_plan_yaml,
)
from app.generation.schemas import PlanCell


def _cells(spec: list[tuple[str, str]]) -> list[PlanCell]:
    return [
        PlanCell(
            category=cat,
            attack_vector=f"vector {i}",
            persona="impatient",
            difficulty="medium",
            coverage_type="adversarial",
        )
        for i, (cat, _) in enumerate(spec)
    ]


def test_allocation_is_deterministic() -> None:
    cells = _cells([("a", "x"), ("a", "y"), ("b", "z"), ("c", "w")])
    r1 = allocate_counts(cells, target_total=100, min_per_category=5)
    r2 = allocate_counts(cells, target_total=100, min_per_category=5)
    assert [c.count for c in r1] == [c.count for c in r2]


def test_allocation_hits_target_and_floor() -> None:
    cells = _cells([("a", "x"), ("a", "y"), ("b", "z"), ("c", "w"), ("d", "v")])
    allocated = allocate_counts(cells, target_total=1000, min_per_category=20)
    total = sum(c.count for c in allocated)
    assert total >= 1000  # floor enforcement only ever adds
    for cat, n in category_totals(allocated).items():
        assert n >= 20, f"{cat} below floor"


def test_floor_enforced_when_target_small() -> None:
    # target far below (categories * floor): floor must still be met.
    cells = _cells([("a", "x"), ("b", "y"), ("c", "z")])
    allocated = allocate_counts(cells, target_total=2, min_per_category=4)
    for cat, n in category_totals(allocated).items():
        assert n >= 4


def test_empty_cells() -> None:
    assert allocate_counts([], 100, 10) == []


def test_yaml_roundtrip() -> None:
    cells = allocate_counts(_cells([("a", "x"), ("b", "y")]), target_total=50, min_per_category=5)
    text = build_test_plan_yaml(cells, target_total=50)
    parsed = parse_test_plan_yaml(text)
    assert parsed["target_total"] == 50
    assert parsed["total_scenarios"] == sum(c.count for c in cells)
    assert len(parsed["cells"]) == 2
    assert parsed["category_totals"] == category_totals(cells)
