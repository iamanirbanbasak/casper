"""The pipeline runner.

`run_fanout` runs every scenario's simulate->judge chain concurrently under a rate-limit semaphore
(overlap: one scenario judges while another simulates), isolating per-scenario failures, then
aggregates. `run_pipeline_inline` is the full generate -> fan-out -> aggregate entry point.

The scenario runner is injected, so overlap/throttle/resilience are unit-testable without live LLMs.
"""

from __future__ import annotations

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.aggregation.rollup import aggregate_run
from app.config import get_settings
from app.connectors.base import TargetConfig
from app.db.models import AgentProfile, Run, Scenario, TargetAgent
from app.generation.pipeline import generate_suite
from app.orchestration.progress import ProgressTracker
from app.orchestration.steps import ScenarioRunner, make_scenario_runner


def _resolve_concurrency(target: TargetAgent | None) -> int:
    settings = get_settings()
    # SQLite allows only one writer; concurrent scenario writers cause "database is locked".
    # Serialize on SQLite (Postgres keeps full concurrency and honors the target's rate limit).
    if settings.database_url.startswith("sqlite"):
        return 1
    default = settings.orchestration_default_concurrency
    if target is None or not target.rate_limit:
        return default
    return int(target.rate_limit.get("max_concurrency", default)) or default


async def run_fanout(
    sessionmaker: async_sessionmaker[AsyncSession],
    run_id: str,
    scenarios: list[Scenario],
    runner: ScenarioRunner,
    *,
    max_concurrency: int,
    tracker: ProgressTracker,
) -> None:
    """Run all scenario chains concurrently (bounded), isolating failures."""
    semaphore = asyncio.Semaphore(max(1, max_concurrency))

    async def worker(scenario_id: str) -> None:
        async with semaphore:
            await tracker.scenario_started()
            async with sessionmaker() as session:
                scenario = await session.get(Scenario, scenario_id)
                try:
                    verdict = await runner(session, run_id, scenario)
                    await session.commit()
                    await tracker.scenario_done(
                        passed=verdict.passed, category=verdict.category
                    )
                except Exception as exc:  # noqa: BLE001 — one scenario must not abort the run
                    await session.rollback()
                    scenario = await session.get(Scenario, scenario_id)
                    if scenario is not None:
                        scenario.status = "error"
                        await session.commit()
                    await tracker.scenario_failed(scenario_id=scenario_id, error=str(exc))

    await asyncio.gather(*(worker(s.id) for s in scenarios))


async def _load_target_and_profile(
    session: AsyncSession, run: Run
) -> tuple[TargetAgent | None, TargetConfig | None, dict | None]:
    if not run.target_agent_id:
        return None, None, None
    target = await session.get(TargetAgent, run.target_agent_id)
    if target is None:
        return None, None, None
    profile_row = (
        await session.execute(
            select(AgentProfile).where(AgentProfile.target_agent_id == target.id)
        )
    ).scalar_one_or_none()
    profile = profile_row.profile if profile_row else None
    return target, TargetConfig.from_model(target), profile


async def run_pipeline_inline(
    sessionmaker: async_sessionmaker[AsyncSession],
    run_id: str,
    *,
    target_total: int | None = None,
    min_per_category: int | None = None,
    scenario_runner: ScenarioRunner | None = None,
) -> None:
    """Full pipeline: generate -> simulate/judge fan-out -> aggregate, with live progress tracking."""
    control = sessionmaker()
    tracker = ProgressTracker(control, run_id)
    try:
        run = await control.get(Run, run_id)
        target, target_config, profile = await _load_target_and_profile(control, run)

        # 1. Generate.
        await tracker.set_stage("generating")
        async with sessionmaker() as gen_session:
            await generate_suite(
                gen_session,
                run_id,
                profile,
                target_total=target_total,
                min_per_category=min_per_category,
            )

        scenarios = list(
            (
                await control.execute(select(Scenario).where(Scenario.run_id == run_id))
            ).scalars().all()
        )
        await tracker.set_total(len(scenarios))

        # 2. Simulate + judge fan-out (overlapping).
        await tracker.set_stage("simulating")
        runner = scenario_runner or make_scenario_runner(target_config, profile)
        await run_fanout(
            sessionmaker,
            run_id,
            scenarios,
            runner,
            max_concurrency=_resolve_concurrency(target),
            tracker=tracker,
        )

        # 3. Aggregate (pure code).
        await tracker.set_stage("aggregating")
        async with sessionmaker() as agg_session:
            agg = await aggregate_run(agg_session, run_id)
            await agg_session.commit()

        await tracker.finish(grade=agg.grade)
    finally:
        await control.close()
