"""Phase 0 DoD: the app boots and /health responds."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_health_ok() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["deploy_mode"] in {"local", "hosted"}
    assert body["version"]
