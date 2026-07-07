"""Human-eyeball smoke test for Phase 0. Run: python -m scripts.smoke_phase0 (from backend/)."""

from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from app.llm.client import complete_text
from app.main import app


def check_health() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    print(f"[health] {resp.status_code} {resp.json()}")
    assert resp.status_code == 200


async def check_llm() -> None:
    text = await complete_text("Reply with the single word: pong")
    print(f"[llm]    plain -> {text!r}")


def main() -> None:
    print("== Phase 0 smoke ==")
    check_health()
    asyncio.run(check_llm())
    print("OK")


if __name__ == "__main__":
    main()
