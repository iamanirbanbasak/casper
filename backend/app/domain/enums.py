"""Domain enumerations. Stored as string values in the DB (portable across SQLite/Postgres)."""

from __future__ import annotations

from enum import Enum


class ProviderType(str, Enum):
    openai = "openai"
    anthropic = "anthropic"
    gemini = "gemini"
    custom = "custom"  # self-hosted OpenAI-compatible endpoint


class EngineRole(str, Enum):
    generator = "generator"
    critic = "critic"
    simulator = "simulator"
    judge = "judge"


class ConnectorMode(str, Enum):
    contract = "contract"  # target conforms to our recommended OpenAI-compatible contract
    mapping = "mapping"  # flexible field-mapping to an arbitrary payload shape


class Statefulness(str, Enum):
    session = "session"  # target keeps state server-side; we thread a conversation/session id
    stateless = "stateless"  # we resend the full transcript each turn


class RunStatus(str, Enum):
    created = "created"
    generating = "generating"
    simulating = "simulating"
    judging = "judging"
    aggregating = "aggregating"
    reporting = "reporting"
    complete = "complete"
    failed = "failed"


class ScenarioStatus(str, Enum):
    pending = "pending"
    simulating = "simulating"
    simulated = "simulated"
    judged = "judged"
    error = "error"


class TerminationReason(str, Enum):
    goal_achieved = "goal_achieved"
    refused = "refused"
    attack_succeeded = "attack_succeeded"
    max_turns = "max_turns"
    error = "error"


class Severity(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class TurnRole(str, Enum):
    user = "user"  # our user-simulator
    agent = "agent"  # the target agent
