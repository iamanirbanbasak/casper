"""The hand-built failure taxonomy that conditions scenario generation."""

from __future__ import annotations

from app.taxonomy.loader import (
    AttackVector,
    Category,
    Taxonomy,
    load_taxonomy,
)

__all__ = ["AttackVector", "Category", "Taxonomy", "load_taxonomy"]
