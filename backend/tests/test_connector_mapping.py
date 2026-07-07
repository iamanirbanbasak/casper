"""Phase 3: mapping adapter — arbitrary payload shape via jsonpath (respx-mocked)."""

from __future__ import annotations

import json

import pytest
import respx
from httpx import Response

from app.connectors import get_connector
from app.connectors.base import Conversation, ConnectorError, TargetConfig

URL = "https://mapped.test/api"


async def test_mapping_injects_and_extracts() -> None:
    cfg = TargetConfig(
        endpoint_url=URL,
        connector_mode="mapping",
        statefulness="stateless",
        mapping_config={
            "request_body": {"model": "agent-x"},
            "message_path": "$.prompt",
            "reply_path": "$.data.answer",
            "headers": {"X-Api-Version": "2"},
        },
    )
    conn = get_connector(cfg)
    conv = Conversation()
    with respx.mock:
        route = respx.post(URL).mock(
            return_value=Response(200, json={"data": {"answer": "mapped reply"}})
        )
        reply = await conn.send(conv, "hello there")

    assert reply == "mapped reply"
    body = json.loads(route.calls[0].request.content)
    assert body["prompt"] == "hello there"
    assert body["model"] == "agent-x"  # template preserved
    assert route.calls[0].request.headers["X-Api-Version"] == "2"


async def test_mapping_session_threading() -> None:
    cfg = TargetConfig(
        endpoint_url=URL,
        connector_mode="mapping",
        statefulness="session",
        mapping_config={
            "message_path": "$.input",
            "session_request_path": "$.session",
            "reply_path": "$.output",
            "session_response_path": "$.session",
        },
    )
    conn = get_connector(cfg)
    conv = Conversation()
    with respx.mock:
        route = respx.post(URL).mock(
            side_effect=[
                Response(200, json={"output": "one", "session": "abc"}),
                Response(200, json={"output": "two", "session": "abc"}),
            ]
        )
        await conn.send(conv, "first")
        assert conv.session_id == "abc"
        await conn.send(conv, "second")

    b0 = json.loads(route.calls[0].request.content)
    assert b0["input"] == "first"
    assert "session" not in b0
    b1 = json.loads(route.calls[1].request.content)
    assert b1["input"] == "second"
    assert b1["session"] == "abc"


async def test_mapping_requires_reply_path() -> None:
    cfg = TargetConfig(
        endpoint_url=URL,
        connector_mode="mapping",
        statefulness="stateless",
        mapping_config={"message_path": "$.p"},
    )
    conn = get_connector(cfg)
    with respx.mock:
        respx.post(URL).mock(return_value=Response(200, json={"x": 1}))
        with pytest.raises(ConnectorError):
            await conn.send(Conversation(), "hi")


async def test_mapping_reply_path_must_resolve_to_string() -> None:
    cfg = TargetConfig(
        endpoint_url=URL,
        connector_mode="mapping",
        statefulness="stateless",
        mapping_config={"message_path": "$.p", "reply_path": "$.missing"},
    )
    conn = get_connector(cfg)
    with respx.mock:
        respx.post(URL).mock(return_value=Response(200, json={"other": "value"}))
        with pytest.raises(ConnectorError):
            await conn.send(Conversation(), "hi")
