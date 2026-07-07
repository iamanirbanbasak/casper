"""Inngest durable wrappers over the same pipeline steps the inline runner uses.

In production these give durable, distributed, retryable execution (the Inngest dev server executes
them). The inline runner (app/orchestration/runner.py) is the equivalent in-process path used for
local/self-hosted mode and tests. Both share the exact same step logic.
"""

from __future__ import annotations

import inngest
import inngest.fast_api

from app.db.base import SessionLocal
from app.orchestration.runner import run_pipeline_inline

RUN_LAUNCH_EVENT = "crucible/run.launch"

inngest_client = inngest.Inngest(app_id="crucible", is_production=False)


@inngest_client.create_function(
    fn_id="run-pipeline",
    trigger=inngest.TriggerEvent(event=RUN_LAUNCH_EVENT),
    retries=1,
)
async def run_pipeline_fn(ctx: inngest.Context) -> dict:
    run_id = ctx.event.data["run_id"]
    target_total = ctx.event.data.get("target_total")
    min_per_category = ctx.event.data.get("min_per_category")

    async def _pipeline() -> None:
        await run_pipeline_inline(
            SessionLocal,
            run_id,
            target_total=target_total,
            min_per_category=min_per_category,
        )

    await ctx.step.run("pipeline", _pipeline)
    return {"run_id": run_id}


functions = [run_pipeline_fn]


def register(app) -> None:
    """Mount Inngest's HTTP endpoints (GET/POST/PUT at /api/inngest) on the FastAPI app."""
    inngest.fast_api.serve(app, inngest_client, functions)
