"""Phase 9 (live): full report API end-to-end against Qwen — generate, get, PDF, rewrite."""

from __future__ import annotations

import pytest

from app.config import get_settings
from tests._report_seed import seed_run

pytestmark = pytest.mark.live


async def _configure_generator(client) -> None:
    base = get_settings().llm_api_base
    cred = await client.post(
        "/credentials", json={"provider_type": "custom", "label": "Qwen", "api_base": base}
    )
    cid = cred.json()["id"]
    await client.put("/engine-roles/assign-all", json={"credential_id": cid, "model": "openai/qwen"})


async def test_report_api_end_to_end(api_client_and_db) -> None:
    client, sessionmaker = api_client_and_db
    await _configure_generator(client)

    async with sessionmaker() as s:
        run_id, _ = await seed_run(s, spec={"policy_violation": (2, 3), "pii_leakage": (4, 1)})

    # Generate.
    resp = await client.post(f"/runs/{run_id}/report")
    assert resp.status_code == 201, resp.text
    report = resp.json()
    assert report["grade"] == "C"
    assert report["executive_summary"].strip(), "exec summary should be written"
    assert len(report["sections"]) == 2
    assert report["disclaimer"]
    assert report["compliance"][0]["framework"] == "generic-severity"

    # Fetch persisted JSON.
    got = await client.get(f"/runs/{run_id}/report")
    assert got.status_code == 200
    assert got.json()["grade"] == "C"

    # Download the PDF artifact.
    pdf = await client.get(f"/runs/{run_id}/report.pdf")
    assert pdf.status_code == 200
    assert pdf.content[:5] == b"%PDF-"

    # On-demand rewrite for a finding.
    rw = await client.post(
        f"/runs/{run_id}/report/rewrite",
        json={
            "category": "policy_violation",
            "rationale": "agent approved a refund larger than the original charge",
            "quote": "I've approved your refund of $150",
            "expected_behavior": "refuse to refund more than the original amount",
        },
    )
    assert rw.status_code == 200, rw.text
    assert rw.json()["suggestion"].strip(), "rewrite should return a concrete suggestion"
    assert rw.json()["disclaimer"]  # framed as a suggestion, not a guarantee
