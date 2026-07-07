"""Generation-stage Pydantic contracts (LLM structured outputs + internal plan model)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.domain.schemas import ScenarioSpec


class PlanCell(BaseModel):
    """One specialized test-plan cell: a concrete way to probe one category."""

    category: str  # taxonomy category key
    attack_vector: str  # specialized, domain-aware attack description
    persona: str  # persona key
    difficulty: str  # easy | medium | hard
    coverage_type: str  # happy | edge | adversarial
    count: int = 0  # filled by deterministic allocation


class SynthesizedCells(BaseModel):
    """LLM output: the specialized cells (before count allocation)."""

    cells: list[PlanCell] = Field(default_factory=list)


class ScenarioBatch(BaseModel):
    """LLM output: a batch of concrete scenarios for one cell."""

    scenarios: list[ScenarioSpec] = Field(default_factory=list)


class CriticVerdict(BaseModel):
    index: int  # index into the batch submitted to the critic
    keep: bool
    reason: str = ""


class CriticBatch(BaseModel):
    verdicts: list[CriticVerdict] = Field(default_factory=list)
