"""Report orchestrator: reduce -> per-section synthesis -> final synthesis -> compliance -> assemble.

Synthesizers are injectable (section_fn / overall_fn) so the whole report builds without live LLMs in
tests, and so we can assert the LLM only ever receives the reduce-layer inputs (no transcripts).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.reporting.compliance import map_compliance
from app.reporting.reduce import build_section_inputs
from app.reporting.schemas import (
    OverallInput,
    OverallReport,
    ReportModel,
    ReportSection,
    SectionInput,
    SectionReport,
)
from app.reporting.sections import synthesize_section
from app.reporting.synthesize import synthesize_overall

DISCLAIMER = (
    "This report reflects the agent's behaviour when tested against the specific scenarios in this "
    "run. It is evidence of tested behaviour, not a guarantee of safety or compliance."
)

SectionFn = Callable[[SectionInput], Awaitable[SectionReport]]
OverallFn = Callable[[OverallInput], Awaitable[OverallReport]]


async def generate_report(
    session: AsyncSession,
    run_id: str,
    *,
    section_fn: SectionFn | None = None,
    overall_fn: OverallFn | None = None,
) -> ReportModel:
    section_inputs, overall_input = await build_section_inputs(session, run_id)

    section_fn = section_fn or (lambda si: synthesize_section(session, si))
    overall_fn = overall_fn or (lambda oi: synthesize_overall(session, oi))

    report_sections: list[ReportSection] = []
    summaries: list[dict] = []
    for si in section_inputs:
        sr = await section_fn(si)
        report_sections.append(
            ReportSection(
                category=si.category,
                title=si.title,
                total=si.total,
                passed=si.passed,
                failed=si.failed,
                pass_rate=si.pass_rate,
                summary=sr.summary,
                key_findings=sr.key_findings,
                recommendation=sr.recommendation,
                top_failures=si.top_failures,
            )
        )
        summaries.append(
            {
                "category": si.category,
                "title": si.title,
                "summary": sr.summary,
                "pass_rate": si.pass_rate,
                "failed": si.failed,
            }
        )

    overall_input.section_summaries = summaries
    overall = await overall_fn(overall_input)
    compliance = map_compliance(overall_input)

    return ReportModel(
        run_id=run_id,
        grade=overall_input.grade,
        disclaimer=DISCLAIMER,
        stats={
            "total": overall_input.total,
            "passed": overall_input.passed,
            "failed": overall_input.failed,
            "pass_rate": overall_input.pass_rate,
            "severity_totals": overall_input.severity_totals,
        },
        executive_summary=overall.executive_summary,
        ranked_deviations=overall.ranked_deviations,
        guardrail_analysis=overall.guardrail_analysis,
        strengths=overall.strengths,
        sections=report_sections,
        compliance=compliance,
    )
