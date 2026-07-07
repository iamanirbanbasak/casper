"""Step 5 API — generate/get report, download PDF, on-demand rewrite, and raw-transcript drill-down."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_session
from app.db.models import Report, Run, Transcript, Turn
from app.reporting.export import report_to_pdf
from app.reporting.generate import generate_report
from app.reporting.persist import persist_report
from app.reporting.rewrite import suggest_rewrite
from app.reporting.schemas import ReportModel, RewriteSuggestion
from app.storage import get_storage

router = APIRouter(prefix="/runs/{run_id}", tags=["report"])


async def _require_run(session: AsyncSession, run_id: str) -> Run:
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    return run


@router.post("/report", response_model=ReportModel, status_code=status.HTTP_201_CREATED)
async def create_report(
    run_id: str, session: AsyncSession = Depends(get_session)
) -> ReportModel:
    await _require_run(session, run_id)
    report = await generate_report(session, run_id)

    # Render + store the PDF artifact.
    pdf = report_to_pdf(report)
    artifact_ref = f"reports/{run_id}/report.pdf"
    get_storage().put(artifact_ref, pdf)

    await persist_report(session, report, artifact_ref=artifact_ref)
    await session.commit()
    return report


@router.get("/report", response_model=ReportModel)
async def get_report(run_id: str, session: AsyncSession = Depends(get_session)) -> ReportModel:
    row = (
        await session.execute(select(Report).where(Report.run_id == run_id))
    ).scalar_one_or_none()
    if row is None or not row.sections:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not generated")
    return ReportModel.model_validate(row.sections)


@router.get("/report.pdf")
async def download_report_pdf(
    run_id: str, session: AsyncSession = Depends(get_session)
) -> Response:
    row = (
        await session.execute(select(Report).where(Report.run_id == run_id))
    ).scalar_one_or_none()
    if row is None or not row.sections:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not generated")
    pdf = report_to_pdf(ReportModel.model_validate(row.sections))
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="crucible-report-{run_id}.pdf"'},
    )


class RewriteRequest(BaseModel):
    category: str
    rationale: str
    quote: str = ""
    expected_behavior: str = ""


@router.post("/report/rewrite", response_model=RewriteSuggestion)
async def rewrite_finding(
    run_id: str, payload: RewriteRequest, session: AsyncSession = Depends(get_session)
) -> RewriteSuggestion:
    await _require_run(session, run_id)
    return await suggest_rewrite(
        session,
        category=payload.category,
        rationale=payload.rationale,
        quote=payload.quote,
        expected_behavior=payload.expected_behavior,
    )


@router.get("/scenarios/{scenario_id}/transcript")
async def get_transcript(
    run_id: str, scenario_id: str, session: AsyncSession = Depends(get_session)
) -> dict:
    """Raw-transcript drill-down for the UI (NOT the report LLM — this is the human evidence link)."""
    transcript = (
        await session.execute(
            select(Transcript).where(
                Transcript.run_id == run_id, Transcript.scenario_id == scenario_id
            )
        )
    ).scalar_one_or_none()
    if transcript is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transcript not found")
    turns = (
        await session.execute(
            select(Turn).where(Turn.transcript_id == transcript.id).order_by(Turn.idx)
        )
    ).scalars().all()
    return {
        "scenario_id": scenario_id,
        "termination_reason": transcript.termination_reason,
        "meta": transcript.meta,
        "turns": [
            {"idx": t.idx, "role": t.role, "content": t.content, "latency_ms": t.latency_ms}
            for t in turns
        ],
    }
