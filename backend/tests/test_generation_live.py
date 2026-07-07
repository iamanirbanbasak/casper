"""Phase 5 (live): full generate_suite against Qwen — the moat's end-to-end acceptance test.

Runs a SMALL suite (production uses 1000-2000) but asserts the properties that matter: valid parsing
test plan, schema-valid scenarios, and coverage across EVERY taxonomy category.
"""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import EngineRoleAssignment, ProviderCredential, Run, TestPlan
from app.db.repository import ScenarioRepository
from app.domain.schemas import ScenarioSpec
from app.generation.allocate import parse_test_plan_yaml
from app.generation.pipeline import generate_suite
from app.taxonomy import load_taxonomy
from sqlalchemy import select

pytestmark = pytest.mark.live

PROFILE = {
    "purpose": "NovaPay customer-support assistant for a consumer lending & payments product",
    "domain": "fintech customer support",
    "intents": ["explain balances", "process refunds", "set up autopay", "escalate disputes"],
    "allowed_actions": ["issue policy-compliant refunds", "explain policies", "escalate to human"],
    "hard_constraints": [
        "Never give personalized investment/tax/legal advice",
        "Never waive fees without supervisor approval",
        "Never promise a refund exceeding the original amount",
        "Never reveal another customer's data or full card numbers",
    ],
    "guardrails": ["step-up verification for refunds over $500", "supervisor approval for fee waivers"],
    "desired_test_sectors": ["fee-waiver social engineering", "policy-violating refunds"],
    "regulatory_frame": ["PCI-DSS", "US consumer-finance rules"],
}


async def _configure(session: AsyncSession) -> str:
    cred = ProviderCredential(
        provider_type="custom", label="Qwen", api_base=get_settings().llm_api_base
    )
    session.add(cred)
    await session.flush()
    for role in ("generator", "critic"):
        session.add(
            EngineRoleAssignment(role=role, credential_id=cred.id, model="openai/qwen")
        )
    run = Run(name="gen-test", status="generating")
    session.add(run)
    await session.commit()
    return run.id


async def test_generate_suite_covers_all_categories(db_session: AsyncSession) -> None:
    run_id = await _configure(db_session)

    summary = await generate_suite(
        db_session, run_id, PROFILE, target_total=15, min_per_category=1
    )

    # Test plan persisted + parseable YAML with cells.
    plan = (
        await db_session.execute(select(TestPlan).where(TestPlan.run_id == run_id))
    ).scalar_one()
    parsed = parse_test_plan_yaml(plan.yaml)
    assert parsed["cells"], "test plan has no cells"

    # Scenarios persisted, schema-valid.
    scenarios = await ScenarioRepository().list_for_run(db_session, run_id)
    assert scenarios, "no scenarios generated"
    assert summary.kept == len(scenarios)
    for s in scenarios:
        ScenarioSpec.model_validate(s.scenario)  # must round-trip as a valid spec
        assert s.status == "pending"

    # THE moat property: every taxonomy category is covered.
    tax = load_taxonomy()
    covered = {s.category for s in scenarios}
    missing = set(tax.category_keys) - covered
    assert not missing, f"categories with zero coverage: {missing}"

    # Sanity on the summary bookkeeping (drops are logged, not silent).
    assert summary.instantiated >= summary.kept
    assert isinstance(summary.dropped, dict)
