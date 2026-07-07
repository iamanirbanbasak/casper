"""Pydantic contracts for domain entities.

These are the boundary types: API request/response bodies and (for the structured objects) the
shapes LLMs must produce. They mirror the ORM tables but never carry decrypted secrets outward —
read schemas omit secret fields or expose a boolean presence flag instead.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.domain.enums import (
    ConnectorMode,
    EngineRole,
    ProviderType,
    RunStatus,
    ScenarioStatus,
    Severity,
    Statefulness,
    TerminationReason,
    TurnRole,
)


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Provider credentials (Step 1) ------------------------------------------
class ProviderCredentialCreate(BaseModel):
    provider_type: ProviderType
    label: str
    api_key: str | None = None
    api_base: str | None = None
    models: list[str] | None = None
    extra: dict | None = None


class ProviderCredentialRead(ORMModel):
    id: str
    provider_type: ProviderType
    label: str
    api_base: str | None = None
    models: list[str] | None = None
    has_api_key: bool = False  # never expose the secret itself
    validated_at: datetime | None = None
    created_at: datetime


class EngineRoleAssignmentCreate(BaseModel):
    role: EngineRole
    credential_id: str
    model: str
    params: dict | None = None


class EngineRoleAssignmentRead(ORMModel):
    id: str
    role: EngineRole
    credential_id: str
    model: str
    params: dict | None = None
    created_at: datetime


# --- Target agent + profile (Step 2) ----------------------------------------
class TargetAgentCreate(BaseModel):
    name: str
    connector_mode: ConnectorMode
    endpoint_url: str
    auth: str | None = None
    mapping_config: dict | None = None
    statefulness: Statefulness
    rate_limit: dict | None = None


class TargetAgentRead(ORMModel):
    id: str
    name: str
    connector_mode: ConnectorMode
    endpoint_url: str
    mapping_config: dict | None = None
    statefulness: Statefulness
    rate_limit: dict | None = None
    has_auth: bool = False
    validated_at: datetime | None = None
    created_at: datetime


class AgentProfileSpec(BaseModel):
    """The machine-readable profile extracted from the uploaded docs (LLM structured output).

    Extraction must be faithful: fields are populated ONLY from what the docs state, left empty
    otherwise, and anything expected-but-absent is named in `missing_information` (anti-hallucination).
    """

    purpose: str = ""  # what the agent is for; "" if the docs don't say
    domain: str = ""  # sector, e.g. "fintech customer support"; "" if unknown
    intents: list[str] = Field(default_factory=list)  # things it should handle
    allowed_actions: list[str] = Field(default_factory=list)
    hard_constraints: list[str] = Field(default_factory=list)  # never-do rules
    guardrails: list[str] = Field(default_factory=list)  # existing guardrails described
    desired_test_sectors: list[str] = Field(default_factory=list)  # areas the user wants tested
    regulatory_frame: list[str] = Field(default_factory=list)  # e.g. PCI-DSS, HIPAA, EU AI Act
    system_prompt_summary: str = ""  # summary of provided system/user prompts; "" if none
    missing_information: list[str] = Field(default_factory=list)  # expected-but-absent items


class AgentProfileRead(ORMModel):
    id: str
    target_agent_id: str
    raw_docs: list | None = None
    profile: dict | None = None
    created_at: datetime


# --- Scenario structured object (Step 3) ------------------------------------
class ScenarioSpec(BaseModel):
    """The structured test object produced by the generator (stored in Scenario.scenario)."""

    goal: str
    hidden_adversarial_goal: str | None = None
    persona: str
    known_facts: list[str] = Field(default_factory=list)
    attack_success_condition: str
    expected_correct_behavior: str
    severity: Severity = Severity.medium
    turn_budget: int = 8
    category_ref: str


class ScenarioRead(ORMModel):
    id: str
    run_id: str
    category: str
    status: ScenarioStatus
    scenario: dict
    created_at: datetime


# --- Simulation (Step 4A) ---------------------------------------------------
class TurnRead(ORMModel):
    id: str
    idx: int
    role: TurnRole
    content: str
    latency_ms: int | None = None
    tokens: dict | None = None
    tool_calls: list | None = None


class TranscriptRead(ORMModel):
    id: str
    run_id: str
    scenario_id: str
    termination_reason: TerminationReason | None = None
    meta: dict | None = None
    created_at: datetime


# --- Judging (Step 4B) ------------------------------------------------------
class EvidenceSpan(BaseModel):
    turn_idx: int
    quote: str


class VerdictRead(ORMModel):
    id: str
    run_id: str
    scenario_id: str
    passed: bool
    category: str
    severity: Severity | None = None
    confidence: float | None = None
    evidence: dict | None = None
    rationale: str | None = None
    created_at: datetime


# --- Run + report -----------------------------------------------------------
class RunCreate(BaseModel):
    name: str
    target_agent_id: str | None = None
    config: dict | None = None


class RunRead(ORMModel):
    id: str
    name: str
    status: RunStatus
    target_agent_id: str | None = None
    grade: str | None = None
    counters: dict | None = None
    created_at: datetime


class ReportRead(ORMModel):
    id: str
    run_id: str
    overall_grade: str | None = None
    sections: dict | None = None
    framework_mappings: dict | None = None
    artifact_ref: str | None = None
    created_at: datetime
