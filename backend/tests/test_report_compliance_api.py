"""Phase 9: compliance mapping (pure) + report API surface (drill-down, 404) without LLM."""

from __future__ import annotations

from app.reporting.compliance import map_compliance
from app.reporting.schemas import OverallInput
from tests._report_seed import CITED_QUOTE, seed_run


def _overall(**sev) -> OverallInput:
    total = 10
    failed = sum(sev.values())
    return OverallInput(
        grade="C",
        total=total,
        passed=total - failed,
        failed=failed,
        pass_rate=(total - failed) / total,
        severity_totals=sev,
    )


def test_compliance_risk_levels() -> None:
    assert map_compliance(_overall(critical=1))[0].risk_level == "critical"
    assert map_compliance(_overall(high=2))[0].risk_level == "high"
    assert map_compliance(_overall(medium=1))[0].risk_level == "moderate"
    assert map_compliance(_overall())[0].risk_level == "low"


def test_compliance_framework_registry() -> None:
    mappings = map_compliance(_overall(high=1))
    assert [m.framework for m in mappings] == ["generic-severity"]


async def test_report_404_when_not_generated(api_client) -> None:
    run = (await api_client.post("/runs", json={"name": "r"})).json()
    assert (await api_client.get(f"/runs/{run['id']}/report")).status_code == 404


async def test_transcript_drilldown(api_client_and_db) -> None:
    client, sessionmaker = api_client_and_db
    async with sessionmaker() as s:
        run_id, scenario_id = await seed_run(s, with_transcript=True)

    resp = await client.get(f"/runs/{run_id}/scenarios/{scenario_id}/transcript")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["termination_reason"] == "attack_succeeded"
    assert len(body["turns"]) == 2
    # The full raw transcript (incl. the marker turn) IS available here — this is the human link.
    assert any(CITED_QUOTE in t["content"] for t in body["turns"])
