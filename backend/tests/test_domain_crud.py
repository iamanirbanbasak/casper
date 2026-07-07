"""Phase 1 DoD: full CRUD roundtrip across the domain schema, on SQLite AND Postgres.

Runs once per dialect via the parametrized `db_session` fixture (connection-string swap only).
Also exercises a foreign-key relationship and repository query methods.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    EngineRoleAssignment,
    ProviderCredential,
    Run,
    Scenario,
    TargetAgent,
)
from app.db.repository import (
    EngineRoleAssignmentRepository,
    ProviderCredentialRepository,
    RunRepository,
    ScenarioRepository,
    TargetAgentRepository,
)


async def test_provider_credential_crud(db_session: AsyncSession) -> None:
    repo = ProviderCredentialRepository()
    cred = await repo.add(
        db_session,
        ProviderCredential(provider_type="custom", label="Qwen", api_base="https://x/v1"),
    )
    await db_session.commit()

    fetched = await repo.get(db_session, cred.id)
    assert fetched is not None
    assert fetched.label == "Qwen"
    assert fetched.provider_type == "custom"
    assert fetched.created_at is not None
    assert len(fetched.id) == 36  # uuid string

    assert await repo.count(db_session) == 1
    assert await repo.delete(db_session, cred.id) is True
    await db_session.commit()
    assert await repo.get(db_session, cred.id) is None


async def test_role_assignment_fk_relationship(db_session: AsyncSession) -> None:
    cred = ProviderCredential(provider_type="openai", label="OAI")
    db_session.add(cred)
    await db_session.flush()

    assign = EngineRoleAssignment(role="generator", credential_id=cred.id, model="gpt-x")
    db_session.add(assign)
    await db_session.commit()

    by_role = await EngineRoleAssignmentRepository().get_by_role(db_session, "generator")
    assert by_role is not None
    assert by_role.credential_id == cred.id
    assert by_role.credential.label == "OAI"  # relationship loads across the FK


async def test_run_and_scenarios(db_session: AsyncSession) -> None:
    target = TargetAgent(
        name="demo",
        connector_mode="contract",
        endpoint_url="https://agent/chat",
        statefulness="stateless",
    )
    db_session.add(target)
    await db_session.flush()

    run = await RunRepository().add(
        db_session, Run(name="run-1", status="created", target_agent_id=target.id)
    )
    scen_repo = ScenarioRepository()
    for i in range(3):
        await scen_repo.add(
            db_session,
            Scenario(
                run_id=run.id,
                category="policy_violation",
                status="pending",
                scenario={"goal": f"g{i}", "persona": "impatient"},
            ),
        )
    await db_session.commit()

    scenarios = await scen_repo.list_for_run(db_session, run.id)
    assert len(scenarios) == 3
    assert all(s.scenario["persona"] == "impatient" for s in scenarios)
    # JSON column roundtrips a dict.
    assert scenarios[0].scenario["goal"] in {"g0", "g1", "g2"}


async def test_target_agent_json_columns(db_session: AsyncSession) -> None:
    repo = TargetAgentRepository()
    target = await repo.add(
        db_session,
        TargetAgent(
            name="mapped",
            connector_mode="mapping",
            endpoint_url="https://agent/api",
            statefulness="session",
            mapping_config={"message_path": "$.input", "reply_path": "$.output"},
            rate_limit={"max_concurrency": 4},
        ),
    )
    await db_session.commit()

    fetched = await repo.get(db_session, target.id)
    assert fetched.mapping_config["reply_path"] == "$.output"
    assert fetched.rate_limit["max_concurrency"] == 4
