"""Contract adapter — target conforms to our recommended OpenAI-compatible shape.

Request  (stateless): {"messages": [{role, content}, ...]}                # full history
Request  (session)  : {"messages": [{role:"user", content}], "conversation_id": "<id>"}
Response : OpenAI-style {"choices":[{"message":{"content"}}]}  OR  {"content"/"reply"/"response": "..."}
           optional session echo in "conversation_id" / "session_id".
"""

from __future__ import annotations

from app.connectors.base import Connector, ConnectorError, Conversation

_REPLY_KEYS = ("content", "reply", "response", "output", "message", "text")
_SESSION_KEYS = ("conversation_id", "session_id")


def parse_reply(data: dict) -> str:
    # OpenAI chat-completions shape.
    try:
        content = data["choices"][0]["message"]["content"]
        if isinstance(content, str):
            return content
    except (KeyError, IndexError, TypeError):
        pass
    # Simple flat shapes.
    for key in _REPLY_KEYS:
        value = data.get(key)
        if isinstance(value, str):
            return value
    raise ConnectorError(f"could not parse a reply from response keys: {list(data)}")


def parse_session(data: dict) -> str | None:
    for key in _SESSION_KEYS:
        value = data.get(key)
        if isinstance(value, str) and value:
            return value
    return None


class ContractConnector(Connector):
    async def _exchange(self, conv: Conversation, user_text: str) -> tuple[str, str | None]:
        if self.is_stateless:
            body: dict = {"messages": conv.history}
        else:
            body = {"messages": [{"role": "user", "content": user_text}]}
            if conv.session_id:
                body["conversation_id"] = conv.session_id

        data = await self._post_json(body, self._headers())
        if not isinstance(data, dict):
            raise ConnectorError(f"expected a JSON object response, got {type(data).__name__}")
        return parse_reply(data), parse_session(data)
