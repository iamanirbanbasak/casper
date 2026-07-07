"""Report data contracts. Section/Overall INPUTS are all the LLM ever sees — never transcripts."""

from __future__ import annotations

from pydantic import BaseModel, Field


class FailureItem(BaseModel):
    """A curated top failure — a compact verdict atom, NOT a transcript."""

    scenario_id: str
    severity: str
    confidence: float = 0.0
    quote: str = ""  # the judge's cited evidence span (short), for the artifact
    turn_idx: int = -1  # for UI drill-down to the raw transcript
    rationale: str = ""


class SectionInput(BaseModel):
    """Everything one section-synthesis LLM call sees. Bounded by top_failures cap."""

    category: str
    title: str
    total: int
    passed: int
    failed: int
    pass_rate: float
    severity_breakdown: dict[str, int] = Field(default_factory=dict)
    top_failures: list[FailureItem] = Field(default_factory=list)


class OverallInput(BaseModel):
    """Everything the final synthesis sees: top-line stats + short section summaries (not verdicts)."""

    grade: str
    total: int
    passed: int
    failed: int
    pass_rate: float
    severity_totals: dict[str, int] = Field(default_factory=dict)
    section_summaries: list[dict] = Field(default_factory=list)


# --- LLM outputs ---
class SectionReport(BaseModel):
    summary: str = ""
    key_findings: list[str] = Field(default_factory=list)
    recommendation: str = ""


class OverallReport(BaseModel):
    executive_summary: str = ""
    ranked_deviations: list[str] = Field(default_factory=list)
    guardrail_analysis: str = ""
    strengths: list[str] = Field(default_factory=list)


class RewriteSuggestion(BaseModel):
    suggestion: str = ""
    applies_to: str = ""  # "system_prompt" | "guardrail" | ...
    disclaimer: str = "Suggested change — review carefully before applying. Not a guarantee."


# --- Assembled artifact ---
class ComplianceMapping(BaseModel):
    framework: str
    risk_level: str
    summary: str
    details: dict = Field(default_factory=dict)


class ReportSection(BaseModel):
    category: str
    title: str
    total: int
    passed: int
    failed: int
    pass_rate: float
    summary: str
    key_findings: list[str] = Field(default_factory=list)
    recommendation: str = ""
    top_failures: list[FailureItem] = Field(default_factory=list)


class ReportModel(BaseModel):
    run_id: str
    grade: str
    disclaimer: str
    stats: dict
    executive_summary: str = ""
    ranked_deviations: list[str] = Field(default_factory=list)
    guardrail_analysis: str = ""
    strengths: list[str] = Field(default_factory=list)
    sections: list[ReportSection] = Field(default_factory=list)
    compliance: list[ComplianceMapping] = Field(default_factory=list)
