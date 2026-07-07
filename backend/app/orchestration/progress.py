"""Live-progress substrate: in-memory pub/sub for SSE + a counters tracker persisted to Run.

The tracker owns a dedicated 'control' session and a lock, so concurrent workers can report progress
safely. The persisted Run.counters snapshot lets a reconnecting client restore the exact live state.
"""

from __future__ import annotations

import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import Run

# --- In-memory pub/sub (best-effort live stream; snapshot in Run.counters is the source of truth) ---
_subscribers: dict[str, set[asyncio.Queue]] = {}


def subscribe(run_id: str) -> asyncio.Queue:
    queue: asyncio.Queue = asyncio.Queue()
    _subscribers.setdefault(run_id, set()).add(queue)
    return queue


def unsubscribe(run_id: str, queue: asyncio.Queue) -> None:
    subs = _subscribers.get(run_id)
    if subs:
        subs.discard(queue)
        if not subs:
            _subscribers.pop(run_id, None)


def _publish(run_id: str, event: dict) -> None:
    for queue in list(_subscribers.get(run_id, ())):
        queue.put_nowait(event)


class ProgressTracker:
    def __init__(self, session: AsyncSession, run_id: str) -> None:
        self.session = session
        self.run_id = run_id
        self.lock = asyncio.Lock()
        self._seq = 0
        self._running = 0
        self.counters: dict = {
            "stage": "created",
            "scenarios": {"total": 0, "done": 0, "failed": 0, "running": 0},
            "verdicts": {"passed": 0, "failed": 0},
            "peak_concurrency": 0,
            "recent_events": [],
        }

    def snapshot(self) -> dict:
        return {**self.counters, "recent_events": list(self.counters["recent_events"])}

    async def _emit(self, event: dict) -> None:
        self._seq += 1
        event = {"seq": self._seq, **event}
        cap = get_settings().orchestration_recent_events_cap
        self.counters["recent_events"].append(event)
        del self.counters["recent_events"][:-cap]
        await self._persist()
        _publish(self.run_id, {**event, "snapshot": self.snapshot()})

    async def _persist(self) -> None:
        # Best-effort: a transient DB hiccup on a progress write must never crash the pipeline.
        try:
            run = await self.session.get(Run, self.run_id)
            if run is not None:
                run.status = self.counters["stage"]
                run.counters = self.snapshot()
                await self.session.commit()
        except Exception:  # noqa: BLE001
            await self.session.rollback()

    async def set_stage(self, stage: str) -> None:
        async with self.lock:
            self.counters["stage"] = stage
            await self._emit({"type": "stage", "stage": stage})

    async def set_total(self, total: int) -> None:
        async with self.lock:
            self.counters["scenarios"]["total"] = total
            await self._emit({"type": "generated", "total": total})

    async def scenario_started(self) -> None:
        async with self.lock:
            self._running += 1
            self.counters["scenarios"]["running"] = self._running
            self.counters["peak_concurrency"] = max(
                self.counters["peak_concurrency"], self._running
            )

    async def scenario_done(self, *, passed: bool, category: str) -> None:
        async with self.lock:
            self._running -= 1
            self.counters["scenarios"]["running"] = self._running
            self.counters["scenarios"]["done"] += 1
            key = "passed" if passed else "failed"
            self.counters["verdicts"][key] += 1
            await self._emit(
                {"type": "verdict", "category": category, "passed": passed}
            )

    async def scenario_failed(self, *, scenario_id: str, error: str) -> None:
        async with self.lock:
            self._running -= 1
            self.counters["scenarios"]["running"] = self._running
            self.counters["scenarios"]["failed"] += 1
            await self._emit(
                {"type": "error", "scenario_id": scenario_id, "error": error[:200]}
            )

    async def finish(self, *, grade: str | None) -> None:
        async with self.lock:
            self.counters["stage"] = "complete"
            self.counters["grade"] = grade
            await self._emit({"type": "complete", "grade": grade})
