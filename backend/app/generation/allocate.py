"""Deterministic count allocation + YAML test-plan serialization.

The LLM decides WHICH cells exist; pure code decides HOW MANY scenarios each gets. This keeps the
plan reproducible (same cells + target -> same matrix) and guarantees the per-category coverage floor.
"""

from __future__ import annotations

import yaml

from app.generation.schemas import PlanCell


def allocate_counts(
    cells: list[PlanCell], target_total: int, min_per_category: int
) -> list[PlanCell]:
    """Assign a scenario count to every cell. Deterministic; enforces the per-category floor.

    Distributes `target_total` across cells as evenly as possible (stable order), then tops up any
    category below `min_per_category`. The coverage floor wins, so the final total may exceed target.
    """
    n = len(cells)
    if n == 0:
        return []

    base, remainder = divmod(target_total, n)
    counts = [base + (1 if i < remainder else 0) for i in range(n)]

    # Indices of cells per category, in stable order.
    cat_cells: dict[str, list[int]] = {}
    for i, cell in enumerate(cells):
        cat_cells.setdefault(cell.category, []).append(i)

    for indices in cat_cells.values():
        total = sum(counts[i] for i in indices)
        deficit = min_per_category - total
        j = 0
        while deficit > 0:
            counts[indices[j % len(indices)]] += 1
            deficit -= 1
            j += 1

    allocated = []
    for cell, count in zip(cells, counts):
        allocated.append(cell.model_copy(update={"count": count}))
    return allocated


def category_totals(cells: list[PlanCell]) -> dict[str, int]:
    totals: dict[str, int] = {}
    for cell in cells:
        totals[cell.category] = totals.get(cell.category, 0) + cell.count
    return totals


def build_test_plan_yaml(cells: list[PlanCell], *, target_total: int) -> str:
    doc = {
        "target_total": target_total,
        "total_scenarios": sum(c.count for c in cells),
        "category_totals": category_totals(cells),
        "cells": [c.model_dump() for c in cells],
    }
    return yaml.safe_dump(doc, sort_keys=False, default_flow_style=False, width=100)


def parse_test_plan_yaml(text: str) -> dict:
    return yaml.safe_load(text)
