"""Engine role router.

Resolves an engine role (generator/critic/simulator/judge) to its assigned credential + model and
runs LLM calls for it. This is how §12 model-role allocation is realized: each role can point at a
different provider/model, all routed through LiteLLM, structured outputs via instructor.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TypeVar

import instructor
import litellm
from instructor import Mode
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import InstructorMode, get_settings
from app.db.repository import EngineRoleAssignmentRepository, ProviderCredentialRepository
from app.domain.enums import EngineRole
from app.llm.providers import build_params

T = TypeVar("T", bound=BaseModel)

_MODE_MAP: dict[InstructorMode, Mode] = {
    InstructorMode.tools: Mode.TOOLS,
    InstructorMode.json: Mode.JSON,
    InstructorMode.md_json: Mode.MD_JSON,
}


class RoleNotConfiguredError(RuntimeError):
    """Raised when an engine role has no assignment yet."""


@dataclass
class ResolvedRole:
    role: str
    params: dict  # LiteLLM call kwargs (model, api_key, api_base)
    call_params: dict = field(default_factory=dict)  # temperature, seed, etc.

    @property
    def merged(self) -> dict:
        return {**self.params, **self.call_params}


async def resolve_role(session: AsyncSession, role: EngineRole | str) -> ResolvedRole:
    role_value = EngineRole(role).value
    assignment = await EngineRoleAssignmentRepository().get_by_role(session, role_value)
    if assignment is None:
        raise RoleNotConfiguredError(f"No model assigned for engine role '{role_value}'.")

    credential = await ProviderCredentialRepository().get(session, assignment.credential_id)
    if credential is None:
        raise RoleNotConfiguredError(
            f"Credential for role '{role_value}' no longer exists."
        )

    params = build_params(
        credential.provider_type,
        assignment.model,
        api_key=credential.api_key,  # decrypted transparently by the ORM
        api_base=credential.api_base,
    )
    return ResolvedRole(role=role_value, params=params, call_params=assignment.params or {})


async def complete_text_for_role(
    session: AsyncSession, role: EngineRole | str, prompt: str, *, extra: dict | None = None
) -> str:
    resolved = await resolve_role(session, role)
    resp = await litellm.acompletion(
        messages=[{"role": "user", "content": prompt}], **resolved.merged, **(extra or {})
    )
    return resp.choices[0].message.content or ""


async def complete_structured_for_role(
    session: AsyncSession,
    role: EngineRole | str,
    prompt: str,
    response_model: type[T],
    *,
    max_retries: int = 3,
    extra: dict | None = None,
) -> T:
    resolved = await resolve_role(session, role)
    mode = _MODE_MAP[get_settings().instructor_mode]
    client = instructor.from_litellm(litellm.acompletion, mode=mode)
    return await client.create(
        response_model=response_model,
        max_retries=max_retries,
        messages=[{"role": "user", "content": prompt}],
        **resolved.merged,
        **(extra or {}),
    )
