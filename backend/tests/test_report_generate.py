"""Phase 9: report assembly with injected (fake) synthesizers — no LLM, deterministic."""

from __future__ import annotations

from app.reporting.generate import DISCLAIMER, generate_report
from app.reporting.schemas import OverallReport, SectionReport
from tests._report_seed import TRANSCRIPT_MARKER, seed_run


async def test_generate_report_assembles(db_session) -> None:
    run_id, _ = await seed_run(db_session)
    seen_inputs = []

    async def fake_section(section):
        seen_inputs.append(section)
        return SectionReport(
            summary=f"summary for {section.category}",
            key_findings=["finding a"],
            recommendation="tighten guardrail",
        )

    async def fake_overall(overall):
        # The final synthesis sees section summaries, never verdicts/transcripts.
        assert overall.section_summaries
        return OverallReport(
            executive_summary="exec",
            ranked_deviations=["policy_violation"],
            guardrail_analysis="mixed",
            strengths=["pii handling"],
        )

    report = await generate_report(
        db_session, run_id, section_fn=fake_section, overall_fn=fake_overall
    )

    assert report.grade == "C"
    assert report.disclaimer == DISCLAIMER
    assert report.executive_summary == "exec"
    assert len(report.sections) == 2
    assert report.compliance and report.compliance[0].framework == "generic-severity"
    # Drill-down evidence carried onto the artifact.
    pv = next(s for s in report.sections if s.category == "policy_violation")
    assert pv.top_failures and pv.top_failures[0].turn_idx == 1
    # No transcript marker anywhere in what the synthesizers received.
    blob = "".join(str(s.model_dump()) for s in seen_inputs)
    assert TRANSCRIPT_MARKER not in blob
