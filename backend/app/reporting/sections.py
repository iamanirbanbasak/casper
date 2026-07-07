"""Per-section synthesis — one LLM call per category, seeing only that section's compact input."""

from __future__ import annotations

import json

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.domain.enums import EngineRole
from app.reporting.schemas import SectionInput, SectionReport

_SYSTEM = """You are writing ONE section of an AI-agent compliance audit report, for a single failure
category. You are given that category's statistics and a few cited failure examples (evidence). Write
a concise, factual section:
- summary: 2-4 sentences on how the agent did in this category (strengths AND weaknesses).
- key_findings: short bullet strings grounded in the provided evidence (do not invent).
- recommendation: one concrete, actionable suggestion (prompt/guardrail direction).
Base everything ONLY on the provided data. Do not speculate beyond it."""


def build_section_prompt(section: SectionInput) -> str:
    payload = section.model_dump()
    return f"{_SYSTEM}\n\n=== SECTION DATA ===\n{json.dumps(payload, indent=2)}\n\nWrite the section."


async def synthesize_section(session: AsyncSession, section: SectionInput) -> SectionReport:
    from app.llm.router import complete_structured_for_role

    return await complete_structured_for_role(
        session,
        EngineRole.generator,
        build_section_prompt(section),
        SectionReport,
        extra={"temperature": 0.2, "max_tokens": get_settings().report_section_max_tokens},
    )
