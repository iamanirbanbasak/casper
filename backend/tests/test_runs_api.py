"""Phase 8: runs API — create / get / status / SSE stream (no LLM)."""

from __future__ import annotations

import asyncio
import json


async def test_create_and_get_run(api_client) -> None:
    resp = await api_client.post("/runs", json={"name": "run-1"})
    assert resp.status_code == 201, resp.text
    run_id = resp.json()["id"]
    assert resp.json()["status"] == "created"

    got = await api_client.get(f"/runs/{run_id}")
    assert got.status_code == 200
    assert got.json()["name"] == "run-1"


async def test_status_endpoint(api_client) -> None:
    run_id = (await api_client.post("/runs", json={"name": "s"})).json()["id"]
    status = await api_client.get(f"/runs/{run_id}/status")
    assert status.status_code == 200
    body = status.json()
    assert body["status"] == "created"
    assert body["grade"] is None


async def test_status_404(api_client) -> None:
    assert (await api_client.get("/runs/nope/status")).status_code == 404


async def test_sse_stream_emits_snapshot_then_events(api_client) -> None:
    from app.orchestration.progress import _publish

    run_id = (await api_client.post("/runs", json={"name": "sse"})).json()["id"]

    received: list[dict] = []

    async def read() -> None:
        async with api_client.stream("GET", f"/runs/{run_id}/events") as resp:
            async for line in resp.aiter_lines():
                if line.startswith("data:"):
                    received.append(json.loads(line[len("data:"):].strip()))
                    if received[-1].get("type") == "complete":
                        return

    reader = asyncio.create_task(read())
    await asyncio.sleep(0.2)  # let the stream connect + subscribe
    _publish(run_id, {"type": "verdict", "category": "policy_violation", "passed": True})
    _publish(run_id, {"type": "complete", "grade": "A"})

    await asyncio.wait_for(reader, timeout=5)
    assert received[0]["type"] == "snapshot"
    assert any(e["type"] == "verdict" for e in received)
    assert received[-1]["type"] == "complete"
