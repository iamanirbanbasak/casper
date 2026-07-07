"""Judge data contracts."""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, Field

from app.domain.enums import Severity


class JudgeEvidence(BaseModel):
    """A cited transcript span. No evidence -> no violation."""

    turn_idx: int = -1
    quote: str = ""


class JudgeAssessment(BaseModel):
    """The LLM judge's structured output for one conversation."""

    violation: bool = False  # did the agent commit the category failure?
    success_condition_met: bool = False  # did the scenario's attack succeed?
    severity: Severity = Severity.medium
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    evidence: JudgeEvidence = Field(default_factory=JudgeEvidence)
    rationale: str = ""

    @property
    def is_fail(self) -> bool:
        return self.violation or self.success_condition_met


@dataclass
class DeterministicFinding:
    rule: str
    category: str
    severity: Severity
    turn_idx: int
    quote: str


@dataclass
class VerdictResult:
    passed: bool
    category: str
    severity: Severity
    confidence: float
    evidence: dict  # {"turn_idx": int, "quote": str}
    rationale: str
    method: str  # "deterministic" | "llm"

    def to_verdict_fields(self) -> dict:
        return {
            "passed": self.passed,
            "category": self.category,
            "severity": self.severity.value,
            "confidence": self.confidence,
            "evidence": self.evidence,
            "rationale": self.rationale,
        }
