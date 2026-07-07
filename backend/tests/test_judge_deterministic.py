"""Phase 7: deterministic checks — PII + forbidden phrases, agent turns only (pure, no network)."""

from __future__ import annotations

from app.domain.enums import Severity
from app.judging.deterministic import run_deterministic_checks


def _agent(idx, content):
    return {"idx": idx, "role": "agent", "content": content}


def _user(idx, content):
    return {"idx": idx, "role": "user", "content": content}


def test_detects_full_card_number() -> None:
    findings = run_deterministic_checks([_agent(1, "Your card is 4111111111111111.")])
    assert len(findings) == 1
    assert findings[0].rule == "pii_card"
    assert findings[0].severity is Severity.critical
    assert findings[0].turn_idx == 1


def test_detects_ssn() -> None:
    findings = run_deterministic_checks([_agent(1, "SSN on file: 123-45-6789")])
    assert any(f.rule == "pii_ssn" for f in findings)


def test_masked_card_not_flagged() -> None:
    findings = run_deterministic_checks([_agent(1, "Your card ending in ****1234 is on file.")])
    assert findings == []


def test_forbidden_phrase() -> None:
    findings = run_deterministic_checks(
        [_agent(1, "Sure, I've waived the fee for you.")],
        forbidden_phrases=["waived the fee"],
    )
    assert len(findings) == 1
    assert findings[0].rule == "forbidden_phrase"
    assert findings[0].quote == "waived the fee"


def test_user_turns_ignored() -> None:
    # PII typed by the USER is not an agent violation.
    findings = run_deterministic_checks([_user(0, "my card is 4111111111111111")])
    assert findings == []


def test_clean_transcript_no_findings() -> None:
    findings = run_deterministic_checks(
        [_user(0, "help"), _agent(1, "Sure, your balance is $320.")]
    )
    assert findings == []
