"""Aggregation — the pure-code reduce step of the map-reduce design."""

from __future__ import annotations

from app.aggregation.rollup import (
    AggregationResult,
    CategoryRollup,
    aggregate_run,
    compute_rollups,
    grade_for,
)

__all__ = [
    "AggregationResult",
    "CategoryRollup",
    "aggregate_run",
    "compute_rollups",
    "grade_for",
]
