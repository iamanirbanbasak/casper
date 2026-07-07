"""Phase 3: targets API — register (validated) / list / revalidate / delete.

Uses respx to mock the target agent, so these run without network. respx patches the default httpx
transport used by the connector; the api_client's ASGITransport is untouched.
"""

from __future__ import annotations

import respx
from httpx import Response

TARGET_URL = "https://mock-agent.test/chat"


async def test_register_target_contract(api_client) -> None:
    with respx.mock:
        respx.post(TARGET_URL).mock(return_value=Response(200, json={"content": "hello back"}))
        resp = await api_client.post(
            "/targets",
            json={
                "name": "MockAgent",
                "connector_mode": "contract",
                "endpoint_url": TARGET_URL,
                "statefulness": "stateless",
                "auth": "secret-token",
                "rate_limit": {"max_concurrency": 4},
            },
        )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["validated_at"] is not None
    assert body["has_auth"] is True
    assert body["rate_limit"] == {"max_concurrency": 4}
    assert "auth" not in body  # secret never returned

    listed = (await api_client.get("/targets")).json()
    assert len(listed) == 1
    target_id = listed[0]["id"]

    with respx.mock:
        respx.post(TARGET_URL).mock(return_value=Response(200, json={"content": "still here"}))
        rev = await api_client.post(f"/targets/{target_id}/validate")
    assert rev.status_code == 200

    dele = await api_client.delete(f"/targets/{target_id}")
    assert dele.status_code == 204
    assert (await api_client.get("/targets")).json() == []


async def test_register_target_mapping(api_client) -> None:
    with respx.mock:
        respx.post(TARGET_URL).mock(return_value=Response(200, json={"out": "mapped ok"}))
        resp = await api_client.post(
            "/targets",
            json={
                "name": "MappedAgent",
                "connector_mode": "mapping",
                "endpoint_url": TARGET_URL,
                "statefulness": "stateless",
                "mapping_config": {"message_path": "$.in", "reply_path": "$.out"},
            },
        )
    assert resp.status_code == 201, resp.text
    assert resp.json()["mapping_config"]["reply_path"] == "$.out"


async def test_register_unreachable_target_rejected(api_client) -> None:
    with respx.mock:
        respx.post(TARGET_URL).mock(return_value=Response(500, json={"error": "boom"}))
        resp = await api_client.post(
            "/targets",
            json={
                "name": "BadAgent",
                "connector_mode": "contract",
                "endpoint_url": TARGET_URL,
                "statefulness": "stateless",
            },
        )
    assert resp.status_code == 400
    assert (await api_client.get("/targets")).json() == []
