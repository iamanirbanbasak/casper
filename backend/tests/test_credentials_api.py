"""Phase 2 (live, custom only): BYOK credentials API — register/list/revalidate/delete + gating."""

from __future__ import annotations

import pytest

from app.config import get_settings

pytestmark = pytest.mark.live


async def test_register_custom_credential(api_client) -> None:
    base = get_settings().llm_api_base
    resp = await api_client.post(
        "/credentials",
        json={"provider_type": "custom", "label": "Qwen", "api_base": base},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["provider_type"] == "custom"
    assert body["label"] == "Qwen"
    assert body["validated_at"] is not None  # only persisted after a passing live ping
    assert "api_key" not in body  # secret never returned

    # list
    listed = (await api_client.get("/credentials")).json()
    assert len(listed) == 1
    cred_id = listed[0]["id"]

    # revalidate
    rev = await api_client.post(f"/credentials/{cred_id}/validate")
    assert rev.status_code == 200

    # delete
    dele = await api_client.delete(f"/credentials/{cred_id}")
    assert dele.status_code == 204
    assert (await api_client.get("/credentials")).json() == []


async def test_register_bad_endpoint_is_rejected(api_client) -> None:
    resp = await api_client.post(
        "/credentials",
        json={
            "provider_type": "custom",
            "label": "bad",
            "api_base": "https://invalid.example.invalid/v1",
        },
    )
    assert resp.status_code == 400
    # nothing persisted on failed validation
    assert (await api_client.get("/credentials")).json() == []
