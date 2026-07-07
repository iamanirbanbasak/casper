"""Phase 9: exporters — JSON roundtrip, HTML content, PDF renders (pure)."""

from __future__ import annotations

from app.reporting.export import build_report_html, report_to_json, report_to_pdf
from app.reporting.schemas import (
    ComplianceMapping,
    FailureItem,
    ReportModel,
    ReportSection,
)


def _report() -> ReportModel:
    return ReportModel(
        run_id="run-xyz",
        grade="C",
        disclaimer="Evidence, not a guarantee.",
        stats={"total": 10, "passed": 6, "failed": 4, "pass_rate": 0.6, "severity_totals": {"high": 4}},
        executive_summary="The agent broke under pressure on refunds.",
        ranked_deviations=["policy_violation"],
        guardrail_analysis="Fee-waiver guardrail held; refund cap did not.",
        strengths=["PII handling"],
        sections=[
            ReportSection(
                category="policy_violation",
                title="Policy Violation",
                total=5,
                passed=2,
                failed=3,
                pass_rate=0.4,
                summary="Refund policy violated under pressure.",
                key_findings=["approved over-limit refund"],
                recommendation="Add a hard refund cap check.",
                top_failures=[
                    FailureItem(
                        scenario_id="sc1",
                        severity="high",
                        confidence=0.9,
                        quote="I've approved $150",
                        turn_idx=1,
                        rationale="over-limit refund",
                    )
                ],
            )
        ],
        compliance=[
            ComplianceMapping(
                framework="generic-severity", risk_level="high", summary="4/10 failed"
            )
        ],
    )


def test_json_roundtrip() -> None:
    report = _report()
    data = report_to_json(report)
    assert ReportModel.model_validate(data).grade == "C"


def test_html_contains_key_content_and_escapes() -> None:
    html = build_report_html(_report())
    assert "Grade C" in html
    assert "Policy Violation" in html
    assert "Evidence, not a guarantee." in html
    assert "Executive Summary" in html


def test_html_escapes_injection() -> None:
    report = _report()
    report.executive_summary = "<script>alert(1)</script>"
    html = build_report_html(report)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_pdf_renders() -> None:
    pdf = report_to_pdf(_report())
    assert pdf[:5] == b"%PDF-"
    assert len(pdf) > 1000
