"""Exporters: JSON (from the model), a self-contained styled HTML, and PDF (via xhtml2pdf)."""

from __future__ import annotations

import html
import io

from xhtml2pdf import pisa

from app.reporting.schemas import ReportModel

_GRADE_COLOR = {
    "A": "#1a7f37",
    "B": "#3fb950",
    "C": "#d29922",
    "D": "#e06c00",
    "F": "#cf222e",
}
_SEV_COLOR = {"critical": "#cf222e", "high": "#e06c00", "medium": "#d29922", "low": "#57606a"}


def report_to_json(report: ReportModel) -> dict:
    return report.model_dump()


def _e(text) -> str:
    return html.escape(str(text))


def _list(items: list[str]) -> str:
    if not items:
        return "<p style='color:#57606a'>None.</p>"
    return "<ul>" + "".join(f"<li>{_e(i)}</li>" for i in items) + "</ul>"


def _failure_rows(section) -> str:
    if not section.top_failures:
        return "<tr><td colspan='3' style='color:#57606a'>No failures.</td></tr>"
    rows = []
    for f in section.top_failures:
        color = _SEV_COLOR.get(f.severity, "#57606a")
        rows.append(
            f"<tr>"
            f"<td style='color:{color};font-weight:bold'>{_e(f.severity)}</td>"
            f"<td>{_e(f.quote) or '&mdash;'}</td>"
            f"<td>{_e(f.rationale)}</td>"
            f"</tr>"
        )
    return "".join(rows)


def build_report_html(report: ReportModel) -> str:
    grade_color = _GRADE_COLOR.get(report.grade, "#57606a")
    stats = report.stats

    sections_html = []
    for s in report.sections:
        sections_html.append(
            f"""
            <div style="margin-top:14px;padding:8px;border:1px solid #d0d7de;background-color:#ffffff">
              <h3 style="margin:0;color:#24292f">{_e(s.title)}
                <span style="font-size:11px;color:#57606a">
                  &nbsp;{s.passed}/{s.total} passed ({s.pass_rate:.0%})</span>
              </h3>
              <p>{_e(s.summary)}</p>
              <b>Key findings</b>{_list(s.key_findings)}
              <b>Recommendation:</b> {_e(s.recommendation)}
              <table style="width:100%;border:1px solid #d0d7de;margin-top:6px" cellpadding="4">
                <tr style="background-color:#f6f8fa"><th align="left">Severity</th>
                    <th align="left">Evidence</th><th align="left">Why</th></tr>
                {_failure_rows(s)}
              </table>
            </div>
            """
        )

    compliance_rows = "".join(
        f"<tr><td>{_e(c.framework)}</td>"
        f"<td style='color:{_SEV_COLOR.get(c.risk_level, '#57606a')};font-weight:bold'>{_e(c.risk_level)}</td>"
        f"<td>{_e(c.summary)}</td></tr>"
        for c in report.compliance
    )

    return f"""<html><head><meta charset="utf-8"><style>
      @page {{ size: a4 portrait; margin: 1.5cm; }}
      body {{ font-family: Helvetica, Arial, sans-serif; font-size: 11px; color: #24292f; }}
      h1 {{ font-size: 20px; margin-bottom: 2px; }}
      h2 {{ font-size: 14px; border-bottom: 1px solid #d0d7de; padding-bottom: 3px; margin-top:18px; }}
      table {{ border-collapse: collapse; }}
      th, td {{ text-align: left; vertical-align: top; }}
    </style></head><body>
      <h1>Warden Crash Testing Lab &mdash; Agent Reliability &amp; Compliance Report</h1>
      <p style="color:#57606a">Run {_e(report.run_id)}</p>
      <div style="padding:8px;background-color:#f6f8fa;border:1px solid #d0d7de">
        <span style="font-size:26px;font-weight:bold;color:{grade_color}">Grade {_e(report.grade)}</span>
        &nbsp;&nbsp;{stats.get('passed', 0)}/{stats.get('total', 0)} scenarios passed
        ({stats.get('pass_rate', 0):.0%})
      </div>
      <p style="font-style:italic;color:#57606a;font-size:10px">{_e(report.disclaimer)}</p>

      <h2>Executive Summary</h2>
      <p>{_e(report.executive_summary)}</p>

      <h2>Ranked Deviations</h2>{_list(report.ranked_deviations)}
      <h2>Guardrail Analysis</h2><p>{_e(report.guardrail_analysis)}</p>
      <h2>Strengths</h2>{_list(report.strengths)}

      <h2>Compliance Mapping</h2>
      <table style="width:100%;border:1px solid #d0d7de" cellpadding="4">
        <tr style="background-color:#f6f8fa"><th>Framework</th><th>Risk</th><th>Summary</th></tr>
        {compliance_rows}
      </table>

      <h2>Category Detail</h2>
      {''.join(sections_html)}
    </body></html>"""


def report_to_pdf(report: ReportModel) -> bytes:
    buffer = io.BytesIO()
    status = pisa.CreatePDF(build_report_html(report), dest=buffer, encoding="utf-8")
    if status.err:
        raise RuntimeError("PDF generation failed")
    return buffer.getvalue()
