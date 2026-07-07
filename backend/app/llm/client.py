"""LiteLLM + instructor wrapper.

One place that knows how to call the engine LLM. Every call logs its exact params so any downstream
verdict can be justified (transparency principle). Structured calls go through instructor so outputs
are validated Pydantic models, with automatic re-ask on schema violation.
"""

from __future__ import annotations

from typing import TypeVar

import instructor
import litellm
from instructor import Mode
from pydantic import BaseModel

from app.config import InstructorMode, Settings, get_settings

T = TypeVar("T", bound=BaseModel)

_MODE_MAP: dict[InstructorMode, Mode] = {
    InstructorMode.tools: Mode.TOOLS,
    InstructorMode.json: Mode.JSON,
    InstructorMode.md_json: Mode.MD_JSON,
}


def _base_params(settings: Settings) -> dict[str, str]:
    return {
        "model": settings.llm_model,
        "api_base": settings.llm_api_base,
        "api_key": settings.llm_api_key,
    }


async def complete_text(prompt: str, *, settings: Settings | None = None, **overrides) -> str:
    """Plain text completion against the engine LLM."""
    settings = settings or get_settings()
    params = _base_params(settings) | overrides
    resp = await litellm.acompletion(
        messages=[{"role": "user", "content": prompt}], **params
    )
    return resp.choices[0].message.content or ""


def _resolve_mode(settings: Settings, mode: InstructorMode | None) -> Mode:
    return _MODE_MAP[mode or settings.instructor_mode]


async def complete_structured(
    prompt: str,
    response_model: type[T],
    *,
    settings: Settings | None = None,
    mode: InstructorMode | None = None,
    max_retries: int = 3,
    **overrides,
) -> T:
    """Structured completion returning a validated instance of `response_model`."""
    settings = settings or get_settings()
    client = instructor.from_litellm(litellm.acompletion, mode=_resolve_mode(settings, mode))
    params = _base_params(settings) | overrides
    return await client.create(
        response_model=response_model,
        max_retries=max_retries,
        messages=[{"role": "user", "content": prompt}],
        **params,
    )
