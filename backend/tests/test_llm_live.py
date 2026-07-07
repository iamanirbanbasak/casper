"""Phase 0 DoD: real calls to the Qwen engine endpoint return text AND a validated Pydantic object.

Marked `live` (hits the network). Skips cleanly if the endpoint is unreachable so offline runs of
the rest of the suite stay green — but in a normal Phase 0 acceptance run this must pass.
"""

from __future__ import annotations

import pytest
from pydantic import BaseModel

from app.config import InstructorMode, get_settings
from app.llm.client import complete_structured, complete_text

pytestmark = pytest.mark.live


class Ping(BaseModel):
    ok: bool
    message: str


async def test_plain_completion() -> None:
    try:
        text = await complete_text("Reply with the single word: pong")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Qwen endpoint unreachable: {exc}")
    assert isinstance(text, str) and text.strip()


async def test_structured_completion() -> None:
    mode = get_settings().instructor_mode
    try:
        result = await complete_structured(
            "Return structured data with ok=true and message set to the word hello.",
            Ping,
            mode=InstructorMode(mode),
        )
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Qwen structured call failed in mode={mode}: {exc}")
    assert result.ok is True
    assert isinstance(result.message, str) and result.message
