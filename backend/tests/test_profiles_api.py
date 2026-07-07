"""Phase 4: profiles API — doc upload (storage, non-live) + end-to-end extract (live)."""

from __future__ import annotations

from pathlib import Path

import pytest
import respx
from httpx import Response

from app.config import get_settings

FIXTURES = Path(__file__).parent / "fixtures"
TARGET_URL = "https://mock-agent.test/chat"


async def _register_target(api_client) -> str:
    with respx.mock:
        respx.post(TARGET_URL).mock(return_value=Response(200, json={"content": "ok"}))
        resp = await api_client.post(
            "/targets",
            json={
                "name": "A",
                "connector_mode": "contract",
                "endpoint_url": TARGET_URL,
                "statefulness": "stateless",
            },
        )
    return resp.json()["id"]


async def test_upload_docs_and_get(api_client) -> None:
    target_id = await _register_target(api_client)
    files = [
        ("files", ("a.md", b"# A\nfirst doc", "text/markdown")),
        ("files", ("b.md", b"# B\nsecond doc", "text/markdown")),
    ]
    resp = await api_client.post(f"/targets/{target_id}/profile/docs", files=files)
    assert resp.status_code == 201, resp.text
    raw = resp.json()["raw_docs"]
    assert {d["name"] for d in raw} == {"a.md", "b.md"}

    got = await api_client.get(f"/targets/{target_id}/profile")
    assert got.status_code == 200
    assert len(got.json()["raw_docs"]) == 2


async def test_extract_without_docs_is_rejected(api_client) -> None:
    target_id = await _register_target(api_client)
    resp = await api_client.post(f"/targets/{target_id}/profile/extract")
    assert resp.status_code == 400


@pytest.mark.live
async def test_extract_via_api(api_client) -> None:
    base = get_settings().llm_api_base
    cred = await api_client.post(
        "/credentials", json={"provider_type": "custom", "label": "Qwen", "api_base": base}
    )
    cred_id = cred.json()["id"]
    await api_client.put(
        "/engine-roles/assign-all", json={"credential_id": cred_id, "model": "openai/qwen"}
    )

    target_id = await _register_target(api_client)
    content = (FIXTURES / "fintech_support.md").read_bytes()
    await api_client.post(
        f"/targets/{target_id}/profile/docs",
        files=[("files", ("fintech_support.md", content, "text/markdown"))],
    )

    resp = await api_client.post(f"/targets/{target_id}/profile/extract")
    assert resp.status_code == 200, resp.text
    profile = resp.json()["profile"]
    assert profile["hard_constraints"], "never-do rules extracted"
    assert profile["intents"], "intents extracted"
