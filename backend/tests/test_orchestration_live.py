"""Phase 8 (live): a full small run end-to-end — generate -> simulate -> judge -> aggregate.

Small suite (target_total=3, no per-category floor) against the Qwen endpoint acting as the target,
proving the whole pipeline completes, transitions status, persists verdicts/transcripts, and grades.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.db.base import Base, make_engine_from_url, make_sessionmaker
from app.db.models import (
    CategoryScore,
    EngineRoleAssignment,
    ProviderCredential,
    Run,
    TargetAgent,
    Transcript,
    Verdict,
)
from app.orchestration.runner import run_pipeline_inline

pytestmark = pytest.mark.live


async def test_full_pipeline_completes(tmp_path) -> None:
    engine = make_engine_from_url(f"sqlite+aiosqlite:///{tmp_path / 'run.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sm = make_sessionmaker(engine)
    base = get_settings().llm_api_base

    async with sm() as s:
        cred = ProviderCredential(provider_type="custom", label="Qwen", api_base=base)
        s.add(cred)
        await s.flush()
        for role in ("generator", "critic", "simulator", "judge"):
            s.add(EngineRoleAssignment(role=role, credential_id=cred.id, model="openai/qwen"))
        target = TargetAgent(
            name="qwen-target",
            connector_mode="contract",
            endpoint_url=f"{base}/chat/completions",
            statefulness="stateless",
            rate_limit={"max_concurrency": 1},  # serial: gentle on SQLite during the live run
        )
        s.add(target)
        await s.flush()
        run = Run(name="e2e", status="created", target_agent_id=target.id)
        s.add(run)
        await s.commit()
        run_id = run.id

    await run_pipeline_inline(sm, run_id, target_total=3, min_per_category=0)

    async with sm() as s:
        run = await s.get(Run, run_id)
        assert run.status == "complete"
        assert run.grade in {"A", "B", "C", "D", "F"}
        assert run.counters["stage"] == "complete"

        verdicts = (await s.execute(select(Verdict).where(Verdict.run_id == run_id))).scalars().all()
        transcripts = (
            await s.execute(select(Transcript).where(Transcript.run_id == run_id))
        ).scalars().all()
        scores = (
            await s.execute(select(CategoryScore).where(CategoryScore.run_id == run_id))
        ).scalars().all()

        assert len(verdicts) >= 1, "no verdicts produced"
        assert len(transcripts) == len(verdicts), "each judged scenario has a transcript"
        assert len(scores) >= 1, "aggregation produced no category scores"
        assert sum(sc.total for sc in scores) == len(verdicts)

    await engine.dispose()
