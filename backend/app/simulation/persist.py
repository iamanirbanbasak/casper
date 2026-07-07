"""Persist a simulation outcome as a Transcript + its Turns."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Transcript, Turn
from app.simulation.schemas import SimulationOutcome


async def persist_simulation(
    session: AsyncSession, run_id: str, scenario_id: str, outcome: SimulationOutcome
) -> Transcript:
    transcript = Transcript(
        run_id=run_id,
        scenario_id=scenario_id,
        termination_reason=outcome.termination_reason.value,
        meta={
            "turn_count": outcome.turn_count,
            "session_id": outcome.session_id,
            "error": outcome.error,
        },
    )
    session.add(transcript)
    await session.flush()

    for record in outcome.turns:
        session.add(
            Turn(
                transcript_id=transcript.id,
                idx=record.idx,
                role=record.role.value,
                content=record.content,
                latency_ms=record.latency_ms,
                tokens=record.tokens,
                tool_calls=record.tool_calls,
            )
        )
    await session.flush()
    return transcript
