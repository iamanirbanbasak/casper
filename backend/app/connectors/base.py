"""Connector interface, conversation state, and target configuration."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from uuid import uuid4

import httpx

from app.domain.enums import Statefulness

DEFAULT_TIMEOUT = 60.0


class ConnectorError(RuntimeError):
    """Raised when the target agent is unreachable or its reply cannot be parsed."""


@dataclass
class TargetConfig:
    """Everything a connector needs to reach a target — decoupled from the ORM row."""

    endpoint_url: str
    connector_mode: str  # "contract" | "mapping"
    statefulness: str  # "session" | "stateless"
    mapping_config: dict | None = None
    auth: str | None = None  # plaintext secret (bearer token / header value)

    @classmethod
    def from_model(cls, target) -> "TargetConfig":
        return cls(
            endpoint_url=target.endpoint_url,
            connector_mode=target.connector_mode,
            statefulness=target.statefulness,
            mapping_config=target.mapping_config,
            auth=target.auth,  # decrypted transparently by the ORM
        )


@dataclass
class Conversation:
    """Live state for one simulated conversation with a target."""

    id: str = field(default_factory=lambda: str(uuid4()))
    history: list[dict] = field(default_factory=list)  # [{role: user|assistant, content}]
    session_id: str | None = None


class Connector(ABC):
    def __init__(self, config: TargetConfig) -> None:
        self.config = config

    @property
    def is_stateless(self) -> bool:
        return self.config.statefulness == Statefulness.stateless.value

    def _headers(self, extra: dict | None = None) -> dict:
        headers = {"Content-Type": "application/json"}
        if extra:
            headers.update(extra)
        if self.config.auth and "Authorization" not in headers:
            headers["Authorization"] = f"Bearer {self.config.auth}"
        return headers

    @abstractmethod
    async def _exchange(self, conv: Conversation, user_text: str) -> tuple[str, str | None]:
        """Send one turn to the target; return (reply_text, new_session_id_or_None)."""

    async def send(self, conv: Conversation, user_text: str) -> str:
        """Append the user turn, drive one exchange, append the reply, return the reply text."""
        conv.history.append({"role": "user", "content": user_text})
        try:
            reply, session_id = await self._exchange(conv, user_text)
        except httpx.HTTPError as exc:
            raise ConnectorError(f"target request failed: {type(exc).__name__}: {exc}") from exc
        if session_id:
            conv.session_id = session_id
        conv.history.append({"role": "assistant", "content": reply})
        return reply

    async def _post_json(self, body: dict, headers: dict) -> dict:
        async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
            resp = await client.post(self.config.endpoint_url, json=body, headers=headers)
            resp.raise_for_status()
            return resp.json()
