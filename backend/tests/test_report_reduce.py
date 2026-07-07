"""Phase 9: reduce layer — transcript-free inputs + bounded context (the two core DoD properties)."""

from __future__ import annotations

import json

from app.reporting.reduce import build_section_inputs
from tests._report_seed import CITED_QUOTE, TRANSCRIPT_MARKER, seed_run


async def test_reduce_never_includes_raw_transcript(db_session) -> None:
    run_id, _ = await seed_run(db_session, with_transcript=True)
    sections, overall = await build_section_inputs(db_session, run_id)

    blob = json.dumps([s.model_dump() for s in sections]) + json.dumps(overall.model_dump())
    # The cited evidence quote (from the verdict) is present...
    assert CITED_QUOTE in blob
    # ...but the raw transcript marker (a non-cited turn) is NOT — the LLM never sees transcripts.
    assert TRANSCRIPT_MARKER not in blob


async def test_reduce_stats_match_aggregates(db_session) -> None:
    run_id, _ = await seed_run(
        db_session, spec={"policy_violation": (2, 3), "pii_leakage": (4, 1)}
    )
    sections, overall = await build_section_inputs(db_session, run_id)

    by_cat = {s.category: s for s in sections}
    assert by_cat["policy_violation"].failed == 3
    assert by_cat["policy_violation"].total == 5
    assert by_cat["pii_leakage"].passed == 4
    assert overall.total == 10
    assert overall.failed == 4
    assert overall.severity_totals == {"high": 4}


async def test_reduce_context_is_bounded_by_cap(db_session) -> None:
    # Two runs of very different size: the section's evidence list is capped identically.
    small_id, _ = await seed_run(db_session, spec={"policy_violation": (0, 6)}, with_transcript=False)
    big_id, _ = await seed_run(db_session, spec={"policy_violation": (0, 400)}, with_transcript=False)

    small_sections, _ = await build_section_inputs(db_session, small_id)
    big_sections, _ = await build_section_inputs(db_session, big_id)

    cap = 5  # config default report_top_failures_per_section
    assert len(small_sections[0].top_failures) == cap
    assert len(big_sections[0].top_failures) == cap  # 400 verdicts -> still capped, context bounded

    # Serialized section-input size is essentially independent of run size.
    small_size = len(json.dumps(small_sections[0].model_dump()))
    big_size = len(json.dumps(big_sections[0].model_dump()))
    assert abs(big_size - small_size) < small_size  # not proportional to 400/6
