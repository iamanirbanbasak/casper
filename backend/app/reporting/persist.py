"""Persist an assembled report (derived; regenerable from verdicts + aggregates)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Report
from app.reporting.schemas import ReportModel


async def persist_report(
    session: AsyncSession, report: ReportModel, *, artifact_ref: str | None = None
) -> Report:
    existing = (
        await session.execute(select(Report).where(Report.run_id == report.run_id))
    ).scalar_one_or_none()
    row = existing or Report(run_id=report.run_id)
    row.overall_grade = report.grade
    row.sections = report.model_dump()
    row.framework_mappings = [c.model_dump() for c in report.compliance]
    row.artifact_ref = artifact_ref
    if existing is None:
        session.add(row)
    await session.flush()
    return row
