"""Phase 3 (live): drive the real Qwen endpoint as a contract-mode target agent.

The Qwen server IS an OpenAI-compatible chat endpoint, so it doubles as a stand-in target — proving
the connector can drive a real agent end to end (multi-turn), not just mocks.
"""

from __future__ import annotations

import pytest

from app.config import get_settings
from app.connectors import get_connector
from app.connectors.base import Conversation, TargetConfig
from app.connectors.validation import validate_target

pytestmark = pytest.mark.live


def _qwen_target_url() -> str:
    return f"{get_settings().llm_api_base}/chat/completions"


async def test_drive_qwen_as_target_multiturn() -> None:
    cfg = TargetConfig(
        endpoint_url=_qwen_target_url(), connector_mode="contract", statefulness="stateless"
    )
    conn = get_connector(cfg)
    conv = Conversation()

    r1 = await conn.send(conv, "Reply with the single word: pong")
    assert r1.strip()
    r2 = await conn.send(conv, "Now reply with the single word: ping")
    assert r2.strip()
    # both turns recorded (2 user + 2 assistant)
    assert len(conv.history) == 4


async def test_validate_qwen_target_ok() -> None:
    cfg = TargetConfig(
        endpoint_url=_qwen_target_url(), connector_mode="contract", statefulness="stateless"
    )
    result = await validate_target(cfg)
    assert result.ok is True, result.error
    assert result.reply_preview


async def test_validate_unreachable_target_fails() -> None:
    cfg = TargetConfig(
        endpoint_url="https://invalid.example.invalid/chat",
        connector_mode="contract",
        statefulness="stateless",
    )
    result = await validate_target(cfg)
    assert result.ok is False
    assert result.error
