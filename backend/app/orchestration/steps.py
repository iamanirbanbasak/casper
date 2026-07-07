"""Per-scenario pipeline step: simulate -> persist transcript -> judge -> persist verdict.

`run_scenario` is the live step (reuses phases 3/6/7). `make_scenario_runner` returns a
ScenarioRunner closure; the runner is injectable so the fan-out can be tested without live LLMs.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.connectors import get_connector
from app.connectors.base import TargetConfig
from app.db.models import Scenario, Verdict
from app.domain.schemas import ScenarioSpec
from app.judging.judge import judge_transcript, turns_from_records
from app.judging.persist import persist_verdict
from app.simulation.loop import run_simulation
from app.simulation.persist import persist_simulation
from app.simulation.user_sim import llm_decider

# A ScenarioRunner runs one scenario end-to-end and returns its persisted Verdict.
ScenarioRunner = Callable[[AsyncSession, str, Scenario], Awaitable[Verdict]]


async def run_scenario(
    session: AsyncSession,
    run_id: str,
    scenario: Scenario,
    *,
    target_config: TargetConfig,
    profile: dict | None,
) -> Verdict:
    spec = ScenarioSpec.model_validate(scenario.scenario)
    connector = get_connector(target_config)

    scenario.status = "simulating"
    outcome = await run_simulation(spec, connector, llm_decider(session))
    await persist_simulation(session, run_id, scenario.id, outcome)

    turns = turns_from_records(outcome.turns)
    result = await judge_transcript(session, spec, turns, profile=profile)
    verdict = await persist_verdict(session, run_id, scenario.id, result)

    scenario.status = "judged"
    return verdict


def make_scenario_runner(target_config: TargetConfig, profile: dict | None) -> ScenarioRunner:
    async def runner(session: AsyncSession, run_id: str, scenario: Scenario) -> Verdict:
        return await run_scenario(
            session, run_id, scenario, target_config=target_config, profile=profile
        )

    return runner
