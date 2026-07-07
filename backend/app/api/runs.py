"""Runs API — create, fully-auto launch, live status snapshot, and SSE event stream."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.base import get_session, get_sessionmaker
from app.db.models import Run
from app.db.repository import RunRepository
from app.domain.schemas import RunCreate, RunRead
from app.orchestration.progress import subscribe, unsubscribe
from app.orchestration.runner import run_pipeline_inline

router = APIRouter(prefix="/runs", tags=["runs"])
_repo = RunRepository()


class LaunchRequest(BaseModel):
    target_total: int | None = None
    min_per_category: int | None = None


class RunStatusRead(BaseModel):
    id: str
    status: str
    grade: str | None = None
    counters: dict | None = None


def _to_read(run: Run) -> RunRead:
    return RunRead(
        id=run.id,
        name=run.name,
        status=run.status,
        target_agent_id=run.target_agent_id,
        grade=run.grade,
        counters=run.counters,
        created_at=run.created_at,
    )


@router.post("", response_model=RunRead, status_code=status.HTTP_201_CREATED)
async def create_run(
    payload: RunCreate, session: AsyncSession = Depends(get_session)
) -> RunRead:
    run = Run(
        name=payload.name,
        status="created",
        target_agent_id=payload.target_agent_id,
        config=payload.config,
    )
    await _repo.add(session, run)
    await session.commit()
    return _to_read(run)


@router.post("/{run_id}/launch", status_code=status.HTTP_202_ACCEPTED)
async def launch_run(
    run_id: str,
    payload: LaunchRequest | None = None,
    session: AsyncSession = Depends(get_session),
    sessionmaker: async_sessionmaker[AsyncSession] = Depends(get_sessionmaker),
) -> dict:
    """Fully-auto launch: generate -> simulate -> judge -> aggregate, in the background."""
    run = await _repo.get(session, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")

    payload = payload or LaunchRequest()
    asyncio.create_task(
        run_pipeline_inline(
            sessionmaker,
            run_id,
            target_total=payload.target_total,
            min_per_category=payload.min_per_category,
        )
    )
    return {"run_id": run_id, "status": "launching"}


@router.get("/{run_id}", response_model=RunRead)
async def get_run(run_id: str, session: AsyncSession = Depends(get_session)) -> RunRead:
    run = await _repo.get(session, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    return _to_read(run)


@router.get("/{run_id}/status", response_model=RunStatusRead)
async def get_status(
    run_id: str, session: AsyncSession = Depends(get_session)
) -> RunStatusRead:
    run = await _repo.get(session, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    return RunStatusRead(id=run.id, status=run.status, grade=run.grade, counters=run.counters)


@router.get("/{run_id}/events")
async def stream_events(
    run_id: str, session: AsyncSession = Depends(get_session)
) -> StreamingResponse:
    """SSE stream of live pipeline events. Sends the current snapshot first, then increments."""
    run = await _repo.get(session, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    initial = {"type": "snapshot", "snapshot": run.counters or {}}

    async def event_gen() -> AsyncGenerator[str, None]:
        queue = subscribe(run_id)
        try:
            yield f"data: {json.dumps(initial)}\n\n"
            while True:
                event = await queue.get()
                yield f"data: {json.dumps(event)}\n\n"
                if event.get("type") == "complete":
                    break
        finally:
            unsubscribe(run_id, queue)

    return StreamingResponse(event_gen(), media_type="text/event-stream")
