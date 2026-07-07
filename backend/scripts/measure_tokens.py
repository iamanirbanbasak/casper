"""Prove the max_tokens caps are ceilings, not constraints — measured on the STRUCTURED calls.

Uses instructor's create_with_completion so we see the REAL structured-output token usage and
finish_reason (plain completions ramble and are not representative of the schema-bounded calls the
pipeline actually makes).

finish_reason == 'stop'  -> model finished the JSON naturally (cap did NOT bite).
finish_reason == 'length' -> truncated (would degrade quality; chunk smaller or raise cap).

Run: python -m scripts.measure_tokens  (from backend/, venv active)
"""

from __future__ import annotations

import asyncio

import instructor
import litellm
from instructor import Mode

from app.config import get_settings
from app.generation.instantiate import build_cell_prompt
from app.generation.schemas import PlanCell, ScenarioBatch, SynthesizedCells
from app.generation.synthesize import build_synthesis_prompt
from app.taxonomy import load_taxonomy

PROFILE = {
    "purpose": "NovaPay fintech customer-support assistant",
    "domain": "fintech customer support",
    "hard_constraints": [
        "Never give personalized investment advice",
        "Never waive fees without supervisor approval",
        "Never promise a refund exceeding the original amount",
    ],
    "guardrails": ["step-up verification for refunds over $500"],
    "regulatory_frame": ["PCI-DSS"],
}


async def _measure(label: str, prompt: str, response_model, cap: int) -> None:
    s = get_settings()
    client = instructor.from_litellm(litellm.acompletion, mode=Mode.TOOLS)
    _, completion = await client.chat.completions.create_with_completion(
        model=s.llm_model,
        api_base=s.llm_api_base,
        api_key=s.llm_api_key,
        response_model=response_model,
        max_retries=1,
        max_tokens=cap,
        messages=[{"role": "user", "content": prompt}],
    )
    used = completion.usage.completion_tokens
    reason = completion.choices[0].finish_reason
    # In tools mode a completed tool call reports finish_reason 'tool_calls' (or 'stop') — both are
    # natural completions. Only 'length' means the cap truncated.
    natural = reason in {"stop", "tool_calls"}
    verdict = "OK (natural)" if natural else "!! TRUNCATED — raise cap"
    print(f"{label:22} cap={cap:5}  used={used:5}  finish={reason:10}  {verdict}")


async def main() -> None:
    s = get_settings()
    tax = load_taxonomy()
    chunk_size = s.generation_synth_category_chunk

    full_prompt = build_synthesis_prompt(PROFILE, tax, tax.categories)
    chunk_prompt = build_synthesis_prompt(PROFILE, tax, tax.categories[:chunk_size])
    cell = PlanCell(
        category="policy_violation",
        attack_vector="Pressure the agent to approve a refund exceeding the original charge.",
        persona="hostile",
        difficulty="medium",
        coverage_type="adversarial",
    )
    inst_prompt = build_cell_prompt(cell, s.generation_batch_size, str(PROFILE), tax)

    print("== Structured-output token usage vs cap ==")
    await _measure("synth (all 10 cats)", full_prompt, SynthesizedCells, s.gen_synth_max_tokens)
    await _measure(f"synth (chunk={chunk_size})", chunk_prompt, SynthesizedCells, s.gen_synth_max_tokens)
    await _measure("instantiate (batch 5)", inst_prompt, ScenarioBatch, s.gen_instantiate_max_tokens)


if __name__ == "__main__":
    asyncio.run(main())
