"""generate_suite — orchestrates synthesis -> allocation -> instantiation -> critic -> persistence.

Runs the stages sequentially and persists the TestPlan + Scenarios. Phase 8 will re-wire these same
stage functions into a parallel, durable Inngest pipeline; here they run inline so the moat is
testable end to end on its own.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import Scenario, TestPlan
from app.domain.schemas import ScenarioSpec
from app.generation.allocate import allocate_counts, build_test_plan_yaml, category_totals
from app.generation.critic import CriticResult, critic_filter, dedupe
from app.generation.instantiate import instantiate_cell
from app.generation.synthesize import _profile_summary, synthesize_cells
from app.taxonomy import load_taxonomy


@dataclass
class GenerationSummary:
    target_total: int
    plan_cells: int
    instantiated: int
    kept: int
    dropped: dict[str, int] = field(default_factory=dict)
    restored_categories: list[str] = field(default_factory=list)
    per_category: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "target_total": self.target_total,
            "plan_cells": self.plan_cells,
            "instantiated": self.instantiated,
            "kept": self.kept,
            "dropped": self.dropped,
            "restored_categories": self.restored_categories,
            "per_category": self.per_category,
        }


def _by_category(specs: list[ScenarioSpec]) -> dict[str, list[ScenarioSpec]]:
    grouped: dict[str, list[ScenarioSpec]] = {}
    for s in specs:
        grouped.setdefault(s.category_ref, []).append(s)
    return grouped


def _guarantee_no_empty_category(
    kept: list[ScenarioSpec], instantiated: list[ScenarioSpec]
) -> tuple[list[ScenarioSpec], list[str]]:
    """If filtering zeroed a category that had scenarios, restore its first instantiated one."""
    kept_cats = {s.category_ref for s in kept}
    restored: list[str] = []
    for cat, specs in _by_category(instantiated).items():
        if cat not in kept_cats and specs:
            kept.append(specs[0])
            restored.append(cat)
    return kept, restored


async def generate_suite(
    session: AsyncSession,
    run_id: str,
    profile: dict | None,
    *,
    target_total: int | None = None,
    min_per_category: int | None = None,
) -> GenerationSummary:
    settings = get_settings()
    target = target_total or settings.generation_target_total
    min_per = (
        min_per_category if min_per_category is not None else settings.generation_min_per_category
    )
    tax = load_taxonomy()

    # 1. Synthesize specialized cells + 2. allocate counts (deterministic).
    cells = await synthesize_cells(session, profile, tax)
    cells = allocate_counts(cells, target, min_per)

    # 3. Persist the YAML test plan.
    yaml_text = build_test_plan_yaml(cells, target_total=target)
    session.add(
        TestPlan(run_id=run_id, yaml=yaml_text, matrix={"cells": [c.model_dump() for c in cells]})
    )
    await session.flush()

    # 4. Instantiate scenarios per cell.
    profile_summary = _profile_summary(profile)
    instantiated: list[ScenarioSpec] = []
    for cell in cells:
        instantiated.extend(await instantiate_cell(session, cell, profile_summary, tax=tax))

    # 5. Critic pass: local dedup, then LLM realism filter.
    dedup_res: CriticResult = dedupe(instantiated, settings.generation_dedup_threshold)
    critic_res: CriticResult = await critic_filter(session, dedup_res.kept, profile_summary)
    kept = critic_res.kept

    # 6. Never leave a category empty that had scenarios.
    kept, restored = _guarantee_no_empty_category(kept, instantiated)

    # 7. Persist scenarios.
    for spec in kept:
        session.add(
            Scenario(
                run_id=run_id,
                category=spec.category_ref,
                status="pending",
                scenario=spec.model_dump(),
            )
        )
    await session.commit()

    dropped = dict(dedup_res.drop_summary)
    for reason, n in critic_res.drop_summary.items():
        dropped[reason] = dropped.get(reason, 0) + n

    return GenerationSummary(
        target_total=target,
        plan_cells=len(cells),
        instantiated=len(instantiated),
        kept=len(kept),
        dropped=dropped,
        restored_categories=restored,
        per_category={cat: len(v) for cat, v in _by_category(kept).items()},
    )
