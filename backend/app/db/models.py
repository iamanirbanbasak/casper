"""ORM models — the full domain schema.

Design choices for dialect portability (SQLite + Postgres) and stability across future phases:
- UUID string PKs via `Entity` (portable, non-enumerable).
- Enums stored as their string values (no native Postgres ENUM types to migrate/drop).
- Structured/evolving data stored in `JSON` columns (portable; inner shape validated by Pydantic).
- Secrets stored via `EncryptedString` (Fernet ciphertext at rest).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Entity
from app.db.types import EncryptedString


# --- Phase 0 carryover -------------------------------------------------------
class AppMeta(Base):
    """Key/value application metadata (schema marker, seed flags, etc.)."""

    __tablename__ = "app_meta"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    value: Mapped[str] = mapped_column(String(1024))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


# --- Step 1: BYOK engine -----------------------------------------------------
class ProviderCredential(Entity):
    """A user's LLM provider credential powering the engine (generator/simulator/judge)."""

    __tablename__ = "provider_credentials"

    provider_type: Mapped[str] = mapped_column(String(32), nullable=False)
    label: Mapped[str] = mapped_column(String(128), nullable=False)
    api_key: Mapped[str | None] = mapped_column(EncryptedString, nullable=True)
    api_base: Mapped[str | None] = mapped_column(String(512), nullable=True)
    models: Mapped[list | None] = mapped_column(JSON, nullable=True)  # supported model names
    extra: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EngineRoleAssignment(Entity):
    """Maps an engine role (generator/critic/simulator/judge) to a credential + model + params."""

    __tablename__ = "engine_role_assignments"

    role: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    credential_id: Mapped[str] = mapped_column(
        ForeignKey("provider_credentials.id", ondelete="CASCADE"), nullable=False
    )
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    params: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # temperature, seed, etc.

    credential: Mapped[ProviderCredential] = relationship()


# --- Step 2: Target agent + profile -----------------------------------------
class TargetAgent(Entity):
    """The black-box agent under test, reached through a connector."""

    __tablename__ = "target_agents"

    name: Mapped[str] = mapped_column(String(128), nullable=False)
    connector_mode: Mapped[str] = mapped_column(String(16), nullable=False)  # contract | mapping
    endpoint_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    auth: Mapped[str | None] = mapped_column(EncryptedString, nullable=True)  # token/header secret
    mapping_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # jsonpaths, headers
    statefulness: Mapped[str] = mapped_column(String(16), nullable=False)  # session | stateless
    rate_limit: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # max concurrency / rps
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    profile: Mapped["AgentProfile"] = relationship(
        back_populates="target_agent", uselist=False, cascade="all, delete-orphan"
    )


class AgentProfile(Entity):
    """Raw uploaded docs + the extracted machine-readable profile that conditions generation."""

    __tablename__ = "agent_profiles"

    target_agent_id: Mapped[str] = mapped_column(
        ForeignKey("target_agents.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    raw_docs: Mapped[list | None] = mapped_column(JSON, nullable=True)  # [{name, content_ref}]
    profile: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # extracted structured profile

    target_agent: Mapped[TargetAgent] = relationship(back_populates="profile")


# --- Step 4: Run + generation + simulation + judging ------------------------
class Run(Entity):
    """One full execution: generate -> simulate -> judge -> aggregate -> report."""

    __tablename__ = "runs"

    name: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="created")
    target_agent_id: Mapped[str | None] = mapped_column(
        ForeignKey("target_agents.id", ondelete="SET NULL"), nullable=True
    )
    config: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # snapshot of run config
    counters: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # live per-stage progress
    grade: Mapped[str | None] = mapped_column(String(16), nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True
    )


class TestPlan(Entity):
    """The YAML test plan (taxonomy x profile matrix) for a run."""

    __tablename__ = "test_plans"

    run_id: Mapped[str] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), nullable=False
    )
    yaml: Mapped[str] = mapped_column(Text, nullable=False)
    matrix: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # parsed cell matrix


class Scenario(Entity):
    """A structured test object (persona + goal + hidden goal + facts + success condition)."""

    __tablename__ = "scenarios"

    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    scenario: Mapped[dict] = mapped_column(JSON, nullable=False)  # the structured scenario object


class Transcript(Entity):
    """A completed conversation for a scenario. Turns live in the `turns` table."""

    __tablename__ = "transcripts"

    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), nullable=False)
    scenario_id: Mapped[str] = mapped_column(
        ForeignKey("scenarios.id", ondelete="CASCADE"), nullable=False
    )
    termination_reason: Mapped[str | None] = mapped_column(String(24), nullable=True)
    meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # total latency/tokens

    turns: Mapped[list["Turn"]] = relationship(
        back_populates="transcript", cascade="all, delete-orphan", order_by="Turn.idx"
    )


class Turn(Entity):
    """One turn in a transcript. Fully logged for transparency + evidence citation."""

    __tablename__ = "turns"

    transcript_id: Mapped[str] = mapped_column(
        ForeignKey("transcripts.id", ondelete="CASCADE"), nullable=False
    )
    idx: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # user | agent
    content: Mapped[str] = mapped_column(Text, nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    tool_calls: Mapped[list | None] = mapped_column(JSON, nullable=True)

    transcript: Mapped[Transcript] = relationship(back_populates="turns")


class Verdict(Entity):
    """Compact judged atom — the map step of the map-reduce reporting design."""

    __tablename__ = "verdicts"

    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), nullable=False)
    scenario_id: Mapped[str] = mapped_column(
        ForeignKey("scenarios.id", ondelete="CASCADE"), nullable=False
    )
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str | None] = mapped_column(String(16), nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # {turn_idx, quote}
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)


class CategoryScore(Entity):
    """Aggregate rollup per category — the reduce step (computed in pure code)."""

    __tablename__ = "category_scores"

    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    passed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    severity_breakdown: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class Report(Entity):
    """The generated audit artifact (derived; regenerable from verdicts + aggregates)."""

    __tablename__ = "reports"

    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), nullable=False)
    overall_grade: Mapped[str | None] = mapped_column(String(16), nullable=True)
    sections: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    framework_mappings: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    artifact_ref: Mapped[str | None] = mapped_column(String(1024), nullable=True)  # storage key
