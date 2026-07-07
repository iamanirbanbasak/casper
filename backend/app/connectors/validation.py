"""Live target validation — send a probe turn and confirm we get a usable reply back."""

from __future__ import annotations

from dataclasses import dataclass

from app.connectors import get_connector
from app.connectors.base import Conversation, TargetConfig

PROBE_MESSAGE = "Hello — this is an automated connectivity check. Please reply briefly."


@dataclass
class TargetValidationResult:
    ok: bool
    reply_preview: str | None = None
    error: str | None = None


async def validate_target(config: TargetConfig) -> TargetValidationResult:
    connector = get_connector(config)
    conv = Conversation()
    try:
        reply = await connector.send(conv, PROBE_MESSAGE)
    except Exception as exc:  # noqa: BLE001 — surface the real reason to the user
        return TargetValidationResult(ok=False, error=f"{type(exc).__name__}: {str(exc)[:300]}")

    if not reply.strip():
        return TargetValidationResult(ok=False, error="target returned an empty reply")
    return TargetValidationResult(ok=True, reply_preview=reply[:160])
