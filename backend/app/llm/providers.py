"""Provider-specific LiteLLM parameter construction.

Turns a stored credential (provider_type, model, key, base) into the exact kwargs LiteLLM needs,
applying each provider's model-name convention:
  - openai    : bare model name (e.g. "gpt-4o")            + api_key
  - anthropic : "anthropic/<model>"                        + api_key
  - gemini    : "gemini/<model>" (Google AI Studio)        + api_key
  - custom    : "openai/<model>" (OpenAI-compatible)       + api_base (+ optional api_key)
"""

from __future__ import annotations

from app.domain.enums import ProviderType

# Small, cheap models used only for a validation ping when the caller doesn't specify one.
_DEFAULT_PING_MODEL: dict[ProviderType, str] = {
    ProviderType.openai: "gpt-4o-mini",
    ProviderType.anthropic: "claude-3-5-haiku-latest",
    ProviderType.gemini: "gemini-1.5-flash",
    ProviderType.custom: "default",
}


def default_ping_model(provider_type: ProviderType | str) -> str:
    return _DEFAULT_PING_MODEL[ProviderType(provider_type)]


def _prefixed(model: str, prefix: str) -> str:
    return model if model.startswith(prefix) else f"{prefix}{model}"


def build_params(
    provider_type: ProviderType | str,
    model: str,
    *,
    api_key: str | None = None,
    api_base: str | None = None,
) -> dict:
    """Return LiteLLM completion kwargs for the given provider + model."""
    pt = ProviderType(provider_type)
    params: dict = {}

    if pt == ProviderType.openai:
        params["model"] = model
        if api_key:
            params["api_key"] = api_key

    elif pt == ProviderType.anthropic:
        params["model"] = _prefixed(model, "anthropic/")
        if api_key:
            params["api_key"] = api_key

    elif pt == ProviderType.gemini:
        params["model"] = _prefixed(model, "gemini/")
        if api_key:
            params["api_key"] = api_key

    elif pt == ProviderType.custom:
        # Self-hosted OpenAI-compatible endpoint; api_base is required.
        if not api_base:
            raise ValueError("custom provider requires an api_base (endpoint URL).")
        params["model"] = _prefixed(model, "openai/")
        params["api_base"] = api_base
        params["api_key"] = api_key or "sk-noauth"  # LiteLLM requires the param present

    else:  # pragma: no cover - exhaustive
        raise ValueError(f"Unsupported provider_type: {provider_type}")

    return params
