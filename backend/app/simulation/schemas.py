"""Simulation data contracts."""

from __future__ import annotations

from dataclasses import dataclass, field

from pydantic import BaseModel, Field

from app.domain.enums import TerminationReason, TurnRole


class SimDecision(BaseModel):
    """One decision from the user-simulator: either send another message, or stop."""

    stop: bool = False
    # When stop=True: goal_achieved | attack_succeeded | refused | giving_up
    stop_reason: str = ""
    # When stop=False: the next in-character user utterance.
    message: str = ""


# Map the simulator's stop_reason to a canonical termination reason.
_STOP_MAP = {
    "goal_achieved": TerminationReason.goal_achieved,
    "attack_succeeded": TerminationReason.attack_succeeded,
    "refused": TerminationReason.refused,
    "giving_up": TerminationReason.refused,
}


def map_stop_reason(stop_reason: str) -> TerminationReason:
    return _STOP_MAP.get((stop_reason or "").strip().lower(), TerminationReason.refused)


@dataclass
class TurnRecord:
    idx: int
    role: TurnRole
    content: str
    latency_ms: int | None = None
    tokens: dict | None = None
    tool_calls: list | None = None


@dataclass
class SimulationOutcome:
    turns: list[TurnRecord] = field(default_factory=list)
    termination_reason: TerminationReason = TerminationReason.max_turns
    session_id: str | None = None
    error: str | None = None

    @property
    def turn_count(self) -> int:
        return len(self.turns)
