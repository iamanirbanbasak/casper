"""Persist a judge VerdictResult as a Verdict row (the compact map-reduce atom)."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Verdict
from app.judging.schemas import VerdictResult


async def persist_verdict(
    session: AsyncSession, run_id: str, scenario_id: str, result: VerdictResult
) -> Verdict:
    verdict = Verdict(run_id=run_id, scenario_id=scenario_id, **result.to_verdict_fields())
    session.add(verdict)
    await session.flush()
    return verdict
