"""On-demand rewrite — a concrete prompt/guardrail fix for one finding, framed as a suggestion."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.domain.enums import EngineRole
from app.reporting.schemas import RewriteSuggestion

_SYSTEM = """You are helping an engineer fix a specific failure their AI agent made during testing.
Given the failure category, why it failed, and the cited evidence, propose a CONCRETE, copy-pasteable
change to the agent's system prompt or a guardrail rule that would prevent this failure. Keep it tight
and specific. Set applies_to to "system_prompt" or "guardrail". This is a suggestion, not a guarantee."""


def build_rewrite_prompt(
    category: str, rationale: str, quote: str, expected_behavior: str
) -> str:
    return (
        f"{_SYSTEM}\n\n"
        f"category: {category}\n"
        f"why it failed: {rationale}\n"
        f"cited agent behaviour: {quote}\n"
        f"expected behaviour: {expected_behavior}\n\n"
        "Propose the fix."
    )


async def suggest_rewrite(
    session: AsyncSession,
    *,
    category: str,
    rationale: str,
    quote: str,
    expected_behavior: str = "",
) -> RewriteSuggestion:
    from app.llm.router import complete_structured_for_role

    return await complete_structured_for_role(
        session,
        EngineRole.generator,
        build_rewrite_prompt(category, rationale, quote, expected_behavior),
        RewriteSuggestion,
        extra={"temperature": 0.3, "max_tokens": get_settings().report_rewrite_max_tokens},
    )
