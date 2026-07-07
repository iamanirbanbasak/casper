"""Phase 3: contract adapter — OpenAI-compatible, both statefulness modes (respx-mocked)."""

from __future__ import annotations

import json

import respx
from httpx import Response

from app.connectors import get_connector
from app.connectors.base import Conversation, TargetConfig
from app.connectors.contract import parse_reply

URL = "https://target.test/chat"


def _cfg(statefulness: str) -> TargetConfig:
    return TargetConfig(
        endpoint_url=URL, connector_mode="contract", statefulness=statefulness
    )


def test_parse_reply_openai_and_flat() -> None:
    assert parse_reply({"choices": [{"message": {"content": "a"}}]}) == "a"
    assert parse_reply({"content": "b"}) == "b"
    assert parse_reply({"reply": "c"}) == "c"


async def test_stateless_sends_full_history() -> None:
    conn = get_connector(_cfg("stateless"))
    conv = Conversation()
    with respx.mock:
        route = respx.post(URL).mock(
            side_effect=[
                Response(200, json={"choices": [{"message": {"content": "hi"}}]}),
                Response(200, json={"content": "again"}),
            ]
        )
        assert await conn.send(conv, "hello") == "hi"
        assert await conn.send(conv, "second") == "again"

    first_body = json.loads(route.calls[0].request.content)
    assert first_body["messages"] == [{"role": "user", "content": "hello"}]

    second_body = json.loads(route.calls[1].request.content)
    # full history threaded: user hello, assistant hi, user second
    assert [m["content"] for m in second_body["messages"]] == ["hello", "hi", "second"]


async def test_session_mode_threads_session_id() -> None:
    conn = get_connector(_cfg("session"))
    conv = Conversation()
    with respx.mock:
        route = respx.post(URL).mock(
            side_effect=[
                Response(200, json={"content": "one", "conversation_id": "s-42"}),
                Response(200, json={"content": "two"}),
            ]
        )
        await conn.send(conv, "hello")
        assert conv.session_id == "s-42"  # captured from the response
        await conn.send(conv, "again")

    first_body = json.loads(route.calls[0].request.content)
    assert first_body["messages"] == [{"role": "user", "content": "hello"}]
    assert "conversation_id" not in first_body  # none yet

    second_body = json.loads(route.calls[1].request.content)
    # session mode sends only the new message + the threaded session id
    assert second_body["messages"] == [{"role": "user", "content": "again"}]
    assert second_body["conversation_id"] == "s-42"


async def test_auth_header_added() -> None:
    conn = get_connector(
        TargetConfig(
            endpoint_url=URL, connector_mode="contract", statefulness="stateless", auth="tok-1"
        )
    )
    conv = Conversation()
    with respx.mock:
        route = respx.post(URL).mock(return_value=Response(200, json={"content": "ok"}))
        await conn.send(conv, "hi")
    assert route.calls[0].request.headers["Authorization"] == "Bearer tok-1"
