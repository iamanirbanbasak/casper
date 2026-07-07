"""Live credential validation — a cheap ping so we only ever persist working credentials."""

from __future__ import annotations

from dataclasses import dataclass

import litellm

from app.domain.enums import ProviderType
from app.llm.providers import build_params, default_ping_model


@dataclass
class ValidationResult:
    ok: bool
    detail: str | None = None
    error: str | None = None


async def validate_credential(
    provider_type: ProviderType | str,
    *,
    api_key: str | None = None,
    api_base: str | None = None,
    model: str | None = None,
) -> ValidationResult:
    """Make a tiny completion to confirm the credential/endpoint actually works."""
    ping_model = model or default_ping_model(provider_type)
    try:
        params = build_params(provider_type, ping_model, api_key=api_key, api_base=api_base)
    except ValueError as exc:
        return ValidationResult(ok=False, error=str(exc))

    try:
        resp = await litellm.acompletion(
            messages=[{"role": "user", "content": "ping"}],
            max_tokens=5,
            **params,
        )
        content = (resp.choices[0].message.content or "").strip()
        return ValidationResult(ok=True, detail=f"model responded ({len(content)} chars)")
    except Exception as exc:  # noqa: BLE001 — surface the real provider error to the user
        return ValidationResult(ok=False, error=f"{type(exc).__name__}: {str(exc)[:300]}")
