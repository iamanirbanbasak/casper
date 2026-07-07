"""Mapping adapter — drive an arbitrary target payload shape via jsonpath field mapping.

mapping_config keys (all optional except reply_path):
  request_body          : dict   base request template (default {})
  message_path          : str    jsonpath where the latest user text is injected
  history_path          : str    jsonpath where full history array is injected (stateless mode)
  session_request_path  : str    jsonpath where the session id is injected (session mode)
  reply_path            : str    jsonpath to read the agent reply text from the response  (REQUIRED)
  session_response_path : str    jsonpath to read a returned session id from the response
  headers               : dict   extra request headers
  method                : str    (informational; POST is used)
"""

from __future__ import annotations

import copy

from jsonpath_ng.ext import parse

from app.connectors.base import Connector, ConnectorError, Conversation


def _set(doc: dict, path: str, value) -> None:
    parse(path).update_or_create(doc, value)


def _get_first(doc, path: str):
    matches = parse(path).find(doc)
    return matches[0].value if matches else None


class MappingConnector(Connector):
    def _cfg(self) -> dict:
        cfg = self.config.mapping_config or {}
        if not cfg.get("reply_path"):
            raise ConnectorError("mapping connector requires 'reply_path' in mapping_config")
        return cfg

    async def _exchange(self, conv: Conversation, user_text: str) -> tuple[str, str | None]:
        cfg = self._cfg()
        body = copy.deepcopy(cfg.get("request_body") or {})

        if self.is_stateless and cfg.get("history_path"):
            _set(body, cfg["history_path"], conv.history)
        if cfg.get("message_path"):
            _set(body, cfg["message_path"], user_text)
        if not self.is_stateless and cfg.get("session_request_path") and conv.session_id:
            _set(body, cfg["session_request_path"], conv.session_id)

        data = await self._post_json(body, self._headers(cfg.get("headers")))

        reply = _get_first(data, cfg["reply_path"])
        if not isinstance(reply, str):
            raise ConnectorError(
                f"reply_path {cfg['reply_path']!r} did not resolve to a string (got {type(reply).__name__})"
            )

        session_id = None
        if cfg.get("session_response_path"):
            found = _get_first(data, cfg["session_response_path"])
            session_id = found if isinstance(found, str) and found else None
        return reply, session_id
