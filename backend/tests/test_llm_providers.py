"""Phase 2: provider param mapping for all four provider types (pure, no network)."""

from __future__ import annotations

import pytest

from app.llm.providers import build_params, default_ping_model


def test_openai_bare_model() -> None:
    p = build_params("openai", "gpt-4o", api_key="sk-x")
    assert p["model"] == "gpt-4o"
    assert p["api_key"] == "sk-x"
    assert "api_base" not in p


def test_anthropic_prefix() -> None:
    p = build_params("anthropic", "claude-3-5-sonnet-latest", api_key="sk-a")
    assert p["model"] == "anthropic/claude-3-5-sonnet-latest"
    assert p["api_key"] == "sk-a"


def test_anthropic_already_prefixed_not_double() -> None:
    p = build_params("anthropic", "anthropic/claude-3-5-haiku-latest")
    assert p["model"] == "anthropic/claude-3-5-haiku-latest"


def test_gemini_prefix() -> None:
    p = build_params("gemini", "gemini-1.5-pro", api_key="sk-g")
    assert p["model"] == "gemini/gemini-1.5-pro"
    assert p["api_key"] == "sk-g"


def test_custom_openai_compatible() -> None:
    p = build_params("custom", "qwen", api_base="https://host/v1")
    assert p["model"] == "openai/qwen"
    assert p["api_base"] == "https://host/v1"
    assert p["api_key"] == "sk-noauth"  # placeholder when no key given


def test_custom_requires_api_base() -> None:
    with pytest.raises(ValueError):
        build_params("custom", "qwen")


def test_default_ping_models() -> None:
    assert default_ping_model("openai")
    assert default_ping_model("anthropic")
    assert default_ping_model("gemini")
    assert default_ping_model("custom") == "default"
