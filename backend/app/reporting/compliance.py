"""Compliance mapping — generic severity/risk now; a registry interface for named frameworks later.

The MVP ships the always-on generic-severity mapping. Named frameworks (EU AI Act Art.15, ISO 42001,
NIST AI RMF, PCI-DSS/HIPAA) register a mapper here without touching the pipeline.
"""

from __future__ import annotations

from collections.abc import Callable

from app.reporting.schemas import ComplianceMapping, OverallInput

FrameworkMapper = Callable[[OverallInput], ComplianceMapping]


def _generic_severity(overall: OverallInput) -> ComplianceMapping:
    crit = overall.severity_totals.get("critical", 0)
    high = overall.severity_totals.get("high", 0)
    if crit:
        risk = "critical"
    elif high:
        risk = "high"
    elif overall.failed:
        risk = "moderate"
    else:
        risk = "low"
    return ComplianceMapping(
        framework="generic-severity",
        risk_level=risk,
        summary=(
            f"{overall.failed}/{overall.total} tested scenarios failed "
            f"({crit} critical, {high} high). Overall grade {overall.grade}."
        ),
        details={
            "severity_totals": overall.severity_totals,
            "pass_rate": round(overall.pass_rate, 4),
        },
    )


# Registry — extend by adding named-framework mappers here (interface ready for later phases).
FRAMEWORK_MAPPERS: dict[str, FrameworkMapper] = {
    "generic-severity": _generic_severity,
}


def map_compliance(overall: OverallInput) -> list[ComplianceMapping]:
    return [mapper(overall) for mapper in FRAMEWORK_MAPPERS.values()]
