"""Reduce verdicts + aggregates into bounded section/overall inputs. PURE — reads no transcripts.

This module is the ONLY thing that feeds the report LLM, and it touches only Verdict, CategoryScore,
and Run rows. Raw transcripts (Transcript/Turn) are never loaded here, so they can never reach the
model. Context is bounded by `report_top_failures_per_section` regardless of run size.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.aggregation.rollup import compute_rollups
from app.config import get_settings
from app.db.models import CategoryScore, Run, Verdict
from app.reporting.schemas import FailureItem, OverallInput, SectionInput
from app.taxonomy import load_taxonomy

_SEVERITY_ORDER = {"critical": 3, "high": 2, "medium": 1, "low": 0}


def _title_for(category: str) -> str:
    tax = load_taxonomy()
    try:
        return tax.category(category).title
    except KeyError:
        return category.replace("_", " ").title()


def _failure_item(v: Verdict) -> FailureItem:
    ev = v.evidence or {}
    return FailureItem(
        scenario_id=v.scenario_id,
        severity=v.severity or "medium",
        confidence=v.confidence or 0.0,
        quote=(ev.get("quote") or "")[:280],  # short cited snippet only, never a full transcript
        turn_idx=int(ev.get("turn_idx", -1)),
        rationale=(v.rationale or "")[:280],
    )


async def build_section_inputs(
    session: AsyncSession, run_id: str
) -> tuple[list[SectionInput], OverallInput]:
    cap = get_settings().report_top_failures_per_section

    verdicts = list(
        (await session.execute(select(Verdict).where(Verdict.run_id == run_id))).scalars().all()
    )
    scores = list(
        (
            await session.execute(select(CategoryScore).where(CategoryScore.run_id == run_id))
        ).scalars().all()
    )
    run = await session.get(Run, run_id)

    # Group failed verdicts per category (passes don't need curation).
    failures_by_cat: dict[str, list[Verdict]] = {}
    for v in verdicts:
        if not v.passed:
            failures_by_cat.setdefault(v.category, []).append(v)

    sections: list[SectionInput] = []
    for score in sorted(scores, key=lambda s: s.category):
        ranked = sorted(
            failures_by_cat.get(score.category, []),
            key=lambda v: (_SEVERITY_ORDER.get(v.severity or "medium", 1), v.confidence or 0.0),
            reverse=True,
        )
        sections.append(
            SectionInput(
                category=score.category,
                title=_title_for(score.category),
                total=score.total,
                passed=score.passed,
                failed=score.failed,
                pass_rate=(score.passed / score.total) if score.total else 1.0,
                severity_breakdown=score.severity_breakdown or {},
                top_failures=[_failure_item(v) for v in ranked[:cap]],  # bounded
            )
        )

    agg = compute_rollups(verdicts)
    overall = OverallInput(
        grade=(run.grade if run and run.grade else agg.grade),
        total=agg.total,
        passed=agg.passed,
        failed=agg.failed,
        pass_rate=agg.pass_rate,
        severity_totals=agg.severity_totals,
        section_summaries=[],  # filled after section synthesis
    )
    return sections, overall
