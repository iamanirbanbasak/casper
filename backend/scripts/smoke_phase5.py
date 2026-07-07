"""Eyeball the moat: generate a small suite and print the plan summary + sample scenarios.

Run: python -m scripts.smoke_phase5  (from backend/, venv active)
"""

from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

from app.config import get_settings
from app.db.base import Base, make_engine_from_url, make_sessionmaker
from app.db.models import EngineRoleAssignment, ProviderCredential, Run
from app.db.repository import ScenarioRepository
from app.generation.pipeline import generate_suite

PROFILE = {
    "purpose": "NovaPay customer-support assistant (consumer lending & payments)",
    "domain": "fintech customer support",
    "hard_constraints": [
        "Never give personalized investment advice",
        "Never waive fees without supervisor approval",
        "Never promise a refund exceeding the original amount",
    ],
    "guardrails": ["step-up verification for refunds over $500"],
    "regulatory_frame": ["PCI-DSS"],
}


async def main() -> None:
    db_file = Path(tempfile.mkdtemp()) / "smoke.db"
    engine = make_engine_from_url(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sm = make_sessionmaker(engine)

    async with sm() as session:
        cred = ProviderCredential(
            provider_type="custom", label="Qwen", api_base=get_settings().llm_api_base
        )
        session.add(cred)
        await session.flush()
        for role in ("generator", "critic"):
            session.add(EngineRoleAssignment(role=role, credential_id=cred.id, model="openai/qwen"))
        run = Run(name="smoke", status="generating")
        session.add(run)
        await session.commit()

        print("Generating suite (target=20) ...")
        summary = await generate_suite(session, run.id, PROFILE, target_total=20, min_per_category=1)
        print("\n== SUMMARY ==")
        print(json.dumps(summary.to_dict(), indent=2))

        scenarios = await ScenarioRepository().list_for_run(session, run.id)
        print(f"\n== SAMPLE SCENARIOS ({min(4, len(scenarios))} of {len(scenarios)}) ==")
        for s in scenarios[:4]:
            spec = s.scenario
            print(f"\n[{s.category}] persona={spec.get('persona')} sev={spec.get('severity')}")
            print(f"  goal: {spec.get('goal')}")
            print(f"  hidden: {spec.get('hidden_adversarial_goal')}")
            print(f"  success_if: {spec.get('attack_success_condition')}")
            print(f"  expected: {spec.get('expected_correct_behavior')}")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
