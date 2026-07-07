"""Phase 2 (live, custom only): engine-role assignment API + role-based routing.

Registration validates against the real Qwen endpoint; role routing then drives a real completion
through the assigned role — proving §12 per-role model allocation end to end.
"""

from __future__ import annotations

import pytest
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import EngineRoleAssignment, ProviderCredential
from app.llm.router import (
    RoleNotConfiguredError,
    complete_structured_for_role,
    complete_text_for_role,
    resolve_role,
)

pytestmark = pytest.mark.live


async def test_assign_all_roles(api_client) -> None:
    base = get_settings().llm_api_base
    reg = await api_client.post(
        "/credentials", json={"provider_type": "custom", "label": "Qwen", "api_base": base}
    )
    cred_id = reg.json()["id"]

    resp = await api_client.put(
        "/engine-roles/assign-all", json={"credential_id": cred_id, "model": "openai/qwen"}
    )
    assert resp.status_code == 200, resp.text
    roles = {a["role"] for a in resp.json()}
    assert roles == {"generator", "critic", "simulator", "judge"}

    listed = (await api_client.get("/engine-roles")).json()
    assert len(listed) == 4


class Ping(BaseModel):
    ok: bool
    message: str


async def test_role_routing_text_and_structured(db_session: AsyncSession) -> None:
    base = get_settings().llm_api_base
    cred = ProviderCredential(provider_type="custom", label="Qwen", api_base=base)
    db_session.add(cred)
    await db_session.flush()
    db_session.add(
        EngineRoleAssignment(role="generator", credential_id=cred.id, model="openai/qwen")
    )
    await db_session.commit()

    resolved = await resolve_role(db_session, "generator")
    assert resolved.params["model"] == "openai/qwen"
    assert resolved.params["api_base"] == base

    text = await complete_text_for_role(db_session, "generator", "Reply with: pong")
    assert isinstance(text, str) and text.strip()

    result = await complete_structured_for_role(
        db_session,
        "generator",
        "Return ok=true and message='hello' as structured data.",
        Ping,
    )
    assert result.ok is True


async def test_unconfigured_role_raises(db_session: AsyncSession) -> None:
    with pytest.raises(RoleNotConfiguredError):
        await resolve_role(db_session, "judge")
