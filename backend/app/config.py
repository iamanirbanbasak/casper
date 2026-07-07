"""Application configuration via pydantic-settings.

`DEPLOY_MODE` selects which pluggable implementations (DB/storage/auth) are used so the
same codebase runs local (SQLite + local FS + local auth) and hosted (Postgres + S3 + provider).
"""

from __future__ import annotations

from enum import Enum
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class DeployMode(str, Enum):
    local = "local"
    hosted = "hosted"


class InstructorMode(str, Enum):
    tools = "tools"
    json = "json"
    md_json = "md_json"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    deploy_mode: DeployMode = DeployMode.local

    # SQLAlchemy async URL. SQLite for local/SDK, Postgres for BYO/hosted.
    database_url: str = "sqlite+aiosqlite:///./crucible.db"

    # Engine LLM (development/testing default = self-hosted Qwen 30B, OpenAI-compatible, no auth).
    llm_api_base: str = "https://server.uemcseaiml.org/llm-chat/v1"
    llm_api_key: str = "sk-noauth"
    llm_model: str = "openai/qwen"

    # Structured-output mode for the engine endpoint. Locked by the Phase 0 probe
    # (Qwen endpoint verified to support tools/json/md_json; tools is the most robust).
    instructor_mode: InstructorMode = InstructorMode.tools

    # At-rest encryption key for credentials (used from Phase 1 onward).
    encryption_key: str | None = None

    # Local object-storage root (MD uploads, report artifacts) for local/self-hosted mode.
    storage_dir: str = "./storage"

    # CORS origins for the frontend (comma-separated). Default covers local Next.js dev.
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # --- Scenario generation (Phase 5) ---
    generation_target_total: int = 1200  # production suite size (1000-2000)
    generation_min_per_category: int = 20  # coverage floor per taxonomy category
    generation_batch_size: int = 5  # scenarios requested per LLM call
    generation_dedup_threshold: float = 0.85  # >= this text similarity = near-duplicate
    generation_seed: int = 7  # low-temp seed for reproducible generation

    # Output-token ceilings for structured LLM calls. These are SAFETY CAPS set well above real
    # output length (they prevent the server's low default from truncating), not quality targets.
    # Tune up per deployment/model if you use a batch size or richer scenarios that need more room.
    gen_synth_max_tokens: int = 8000
    gen_instantiate_max_tokens: int = 4000
    gen_critic_max_tokens: int = 2000
    profile_extract_max_tokens: int = 4000

    # Synthesis is chunked by category so each call stays under the engine's output ceiling — this
    # keeps EVERY category fully domain-specialized instead of truncating (which would drop some
    # categories back to generic vectors). Smaller chunk = safer, more calls.
    generation_synth_category_chunk: int = 3

    # --- Simulation (Phase 6) ---
    simulator_max_tokens: int = 1000  # cap for one user-simulator utterance/decision
    simulator_temperature: float = 0.5  # adversarial variety, but bounded for reproducibility
    simulation_hard_turn_cap: int = 12  # absolute ceiling regardless of a scenario's turn_budget

    # --- Judging (Phase 7) ---
    judge_max_tokens: int = 1500  # cap for one judge assessment
    judge_confidence_threshold: float = 0.6  # below this + high severity -> escalate to majority vote
    judge_escalation_votes: int = 3  # total judge votes when escalating (odd number)

    # --- Orchestration (Phase 8) ---
    orchestration_default_concurrency: int = 4  # fan-out cap when a target declares no rate limit
    orchestration_recent_events_cap: int = 50  # ring-buffer size for the live event log

    # --- Reporting (Phase 9) ---
    report_top_failures_per_section: int = 5  # curated evidence cap per category (bounds context)
    report_section_max_tokens: int = 1200
    report_overall_max_tokens: int = 2000
    report_rewrite_max_tokens: int = 800


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton. Clear the cache in tests via `get_settings.cache_clear()`."""
    return Settings()
