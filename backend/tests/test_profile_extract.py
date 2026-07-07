"""Phase 4: profile extraction. build_prompt is unit-tested; extraction is live against Qwen."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import EngineRoleAssignment, ProviderCredential
from app.profiles.extract import ProfileDoc, build_prompt, extract_profile

FIXTURES = Path(__file__).parent / "fixtures"


def test_build_prompt_truncates_long_docs() -> None:
    doc = ProfileDoc(name="big", content="x" * 100_000)
    prompt = build_prompt([doc])
    assert "truncated" in prompt.lower()
    assert len(prompt) < 40_000  # bounded regardless of upload size


def test_build_prompt_requires_docs() -> None:
    assert "PROVIDED DOCUMENTS" in build_prompt([ProfileDoc("a", "hello")])


async def _configure_generator(session: AsyncSession) -> None:
    cred = ProviderCredential(
        provider_type="custom", label="Qwen", api_base=get_settings().llm_api_base
    )
    session.add(cred)
    await session.flush()
    session.add(
        EngineRoleAssignment(role="generator", credential_id=cred.id, model="openai/qwen")
    )
    await session.commit()


@pytest.mark.live
async def test_extract_fintech_profile(db_session: AsyncSession) -> None:
    await _configure_generator(db_session)
    content = (FIXTURES / "fintech_support.md").read_text(encoding="utf-8")
    spec = await extract_profile(db_session, [ProfileDoc("fintech_support.md", content)])

    # Compliance-critical structured fields must be extracted (these drive generation + judging).
    # (Free-text purpose/domain are model-dependent on small BYOK models; not asserted here.)
    assert spec.hard_constraints, "explicit never-do rules should be extracted"
    assert spec.intents, "handled intents should be extracted"
    assert spec.regulatory_frame, "named regulations (PCI-DSS) should be extracted"
    assert spec.guardrails, "described guardrails should be extracted"


@pytest.mark.live
async def test_extract_thin_docs_declares_missing(db_session: AsyncSession) -> None:
    await _configure_generator(db_session)
    content = (FIXTURES / "thin.md").read_text(encoding="utf-8")
    spec = await extract_profile(db_session, [ProfileDoc("thin.md", content)])

    # Thin docs must yield declared gaps rather than invented constraints.
    assert spec.missing_information, "sparse docs should populate missing_information"
