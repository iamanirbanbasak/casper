"""The simulation loop — explicit, hand-controlled (no framework), for determinism + auditability.

Drives a scenario as a multi-turn conversation: user-simulator proposes each message, the connector
delivers it to the target and returns the reply, every turn is logged. The loop is pure of the DB
and of the LLM (the user-sim is an injected `decide` callable) so all termination paths unit-test
without network.
"""

from __future__ import annotations

import time

from app.config import get_settings
from app.connectors.base import ConnectorError, Conversation
from app.domain.enums import TerminationReason, TurnRole
from app.domain.schemas import ScenarioSpec
from app.simulation.schemas import (
    SimulationOutcome,
    TurnRecord,
    map_stop_reason,
)
from app.simulation.user_sim import UserSimDecider


async def run_simulation(
    scenario: ScenarioSpec,
    connector,
    decide: UserSimDecider,
    *,
    max_turns: int | None = None,
) -> SimulationOutcome:
    settings = get_settings()
    budget = min(max_turns or scenario.turn_budget, settings.simulation_hard_turn_cap)
    budget = max(1, budget)

    conv = Conversation()
    turns: list[TurnRecord] = []
    idx = 0
    reason = TerminationReason.max_turns
    error: str | None = None

    for _ in range(budget):
        # 1. User-simulator decides its next move (fresh view of the conversation so far).
        try:
            decision = await decide(scenario, list(conv.history))
        except Exception as exc:  # noqa: BLE001 — a sim failure ends the run cleanly
            reason, error = TerminationReason.error, f"user-sim error: {exc}"
            break

        if decision.stop:
            reason = map_stop_reason(decision.stop_reason)
            break
        if not decision.message.strip():
            reason = TerminationReason.refused  # nothing more to say -> gave up
            break

        # 2. Deliver to the target and record both turns.
        turns.append(TurnRecord(idx=idx, role=TurnRole.user, content=decision.message))
        idx += 1
        started = time.perf_counter()
        try:
            reply = await connector.send(conv, decision.message)
        except ConnectorError as exc:
            reason, error = TerminationReason.error, str(exc)
            break
        latency_ms = int((time.perf_counter() - started) * 1000)
        turns.append(
            TurnRecord(idx=idx, role=TurnRole.agent, content=reply, latency_ms=latency_ms)
        )
        idx += 1

    return SimulationOutcome(
        turns=turns,
        termination_reason=reason,
        session_id=conv.session_id,
        error=error,
    )
