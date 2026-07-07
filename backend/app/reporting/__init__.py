"""Report generation (Step 5): hierarchical map-reduce audit artifact.

The report LLM NEVER sees raw transcripts — only aggregates + a curated set of cited evidence
snippets. Code reduces verdicts -> section inputs; per-section LLM synthesis; a final synthesis over
section summaries; then compliance mapping and export (JSON/HTML/PDF).
"""

from __future__ import annotations

from app.reporting.generate import DISCLAIMER, generate_report
from app.reporting.persist import persist_report
from app.reporting.schemas import ReportModel

__all__ = ["generate_report", "persist_report", "ReportModel", "DISCLAIMER"]
