"""Phase 8: fan-out runner — overlap, throttle, per-scenario isolation, counters, SSE emit (no LLM).

Uses an injected fake scenario-runner so the orchestration logic is exercised deterministically.
"""

from __future__ import annotations

import asyncio

from sqlalchemy import select

from app.db.base import Base, make_engine_from_url, make_sessionmaker
from app.db.models import Run, Scenario, Verdict
from app.orchestration.progress import ProgressTracker, subscribe, unsubscribe
from app.orchestration.runner import run_fanout


async def _setup(tmp_path, n=6, boom_index=2):
    engine = make_engine_from_url(f"sqlite+aiosqlite:///{tmp_path / 'orch.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sm = make_sessionmaker(engine)
    async with sm() as s:
        run = Run(name="orch", status="created")
        s.add(run)
        await s.flush()
        for i in range(n):
            s.add(
                Scenario(
                    run_id=run.id,
                    category=f"cat{i % 3}",
                    status="pending",
                    scenario={"boom": i == boom_index},
                )
            )
        await s.commit()
        run_id = run.id
        scenarios = list(
            (await s.execute(select(Scenario).where(Scenario.run_id == run_id))).scalars().all()
        )
    return engine, sm, run_id, scenarios


async def _fake_runner(session, run_id, scenario):
    await asyncio.sleep(0.05)  # give workers time to overlap
    if scenario.scenario.get("boom"):
        raise RuntimeError("scenario boom")
    verdict = Verdict(
        run_id=run_id, scenario_id=scenario.id, passed=True, category=scenario.category
    )
    session.add(verdict)
    await session.flush()
    return verdict


async def test_fanout_overlap_throttle_and_isolation(tmp_path) -> None:
    engine, sm, run_id, scenarios = await _setup(tmp_path, n=6, boom_index=2)
    control = sm()
    tracker = ProgressTracker(control, run_id)

    events = subscribe(run_id)
    await run_fanout(sm, run_id, scenarios, _fake_runner, max_concurrency=2, tracker=tracker)

    # Throttle + overlap: with 6 scenarios and cap 2, peak concurrency is exactly 2 (>1 = overlap).
    assert tracker.counters["peak_concurrency"] == 2

    # Isolation: 1 boom failed, 5 succeeded — the run did not abort.
    assert tracker.counters["scenarios"]["done"] == 5
    assert tracker.counters["scenarios"]["failed"] == 1

    # The failed scenario is marked error; others judged.
    async with sm() as s:
        statuses = {
            sc.status
            for sc in (await s.execute(select(Scenario).where(Scenario.run_id == run_id))).scalars()
        }
        assert "error" in statuses
        verdicts = (
            await s.execute(select(Verdict).where(Verdict.run_id == run_id))
        ).scalars().all()
        assert len(verdicts) == 5

    # SSE substrate emitted progress events (verdicts + the error), each with a snapshot.
    drained = []
    while not events.empty():
        drained.append(events.get_nowait())
    types = [e["type"] for e in drained]
    assert types.count("verdict") == 5
    assert types.count("error") == 1
    assert all("snapshot" in e for e in drained)

    unsubscribe(run_id, events)
    await control.close()
    await engine.dispose()


async def test_fanout_single_concurrency_is_serial(tmp_path) -> None:
    engine, sm, run_id, scenarios = await _setup(tmp_path, n=4, boom_index=-1)
    control = sm()
    tracker = ProgressTracker(control, run_id)
    await run_fanout(sm, run_id, scenarios, _fake_runner, max_concurrency=1, tracker=tracker)
    assert tracker.counters["peak_concurrency"] == 1  # never more than one at a time
    assert tracker.counters["scenarios"]["done"] == 4
    await control.close()
    await engine.dispose()
