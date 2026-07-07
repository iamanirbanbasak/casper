"""Connector layer — how our engine drives an arbitrary black-box target agent.

One interface (`Connector.send`) with two adapters:
  - contract: the target conforms to our recommended OpenAI-compatible request/response shape.
  - mapping : flexible field-mapping (jsonpath) onto an arbitrary payload shape.

Both honor the target's declared statefulness (server-side session id vs resend full history).
"""

from __future__ import annotations

from app.connectors.base import Connector, Conversation, ConnectorError, TargetConfig
from app.connectors.contract import ContractConnector
from app.connectors.mapping import MappingConnector
from app.domain.enums import ConnectorMode


def get_connector(config: TargetConfig) -> Connector:
    if config.connector_mode == ConnectorMode.mapping.value:
        return MappingConnector(config)
    return ContractConnector(config)


__all__ = [
    "Connector",
    "Conversation",
    "ConnectorError",
    "TargetConfig",
    "ContractConnector",
    "MappingConnector",
    "get_connector",
]
