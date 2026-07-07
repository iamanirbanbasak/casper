"""Phase 2 (live, custom only): credential validation pings the real Qwen endpoint."""

from __future__ import annotations

import pytest

from app.config import get_settings
from app.llm.validation import validate_credential

pytestmark = pytest.mark.live


async def test_custom_credential_validates() -> None:
    base = get_settings().llm_api_base
    result = await validate_credential("custom", api_base=base)
    assert result.ok is True, result.error


async def test_custom_credential_bad_base_fails() -> None:
    result = await validate_credential(
        "custom", api_base="https://invalid.example.invalid/v1"
    )
    assert result.ok is False
    assert result.error
