"""The connector protocol as JSON Schema 2020-12, exported from the Pydantic models.

The models are the source of truth (ADR-0011). The connector generates its types from
these files and validates every inbound message against them at runtime; CI fails when
the committed files differ from a fresh export.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

from dmw.threads.connector_hub.protocol.codec import (
    CONNECTOR_TO_SERVER_ADAPTER,
    SERVER_TO_CONNECTOR_ADAPTER,
)

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import TypeAdapter

CONNECTOR_PROTOCOL_DIRECTORY_NAME: Final = "connector-protocol"
SERVER_TO_CONNECTOR_SCHEMA_FILE_NAME: Final = "server-to-connector.schema.json"
CONNECTOR_TO_SERVER_SCHEMA_FILE_NAME: Final = "connector-to-server.schema.json"
JSON_SCHEMA_DIALECT: Final = "https://json-schema.org/draft/2020-12/schema"
_SCHEMA_ID_PREFIX: Final = "urn:dmw:schema:connector-protocol:1:"


def _without_openapi_discriminators(schema: object) -> object:
    """Drop Pydantic's OpenAPI `discriminator` objects: they are no JSON Schema 2020-12
    keyword, and validators such as Ajv reject them in strict mode. Each union member
    still names its `type` (or `kind`) with `const`, so `oneOf` selects exactly one."""
    if isinstance(schema, dict):
        return {
            key: _without_openapi_discriminators(value)
            for key, value in schema.items()
            if not (key == "discriminator" and isinstance(value, dict) and "propertyName" in value)
        }
    if isinstance(schema, list):
        return [_without_openapi_discriminators(value) for value in schema]
    return schema


def _message_schema(
    adapter: TypeAdapter[object], *, name: str, title: str, description: str
) -> dict[str, object]:
    schema = _without_openapi_discriminators(adapter.json_schema(mode="validation", by_alias=True))
    if not isinstance(schema, dict):
        message = "a JSON Schema is an object"
        raise TypeError(message)
    return {
        "$schema": JSON_SCHEMA_DIALECT,
        "$id": f"{_SCHEMA_ID_PREFIX}{name}",
        "title": title,
        "description": description,
        **schema,
    }


def connector_protocol_schemas() -> dict[str, dict[str, object]]:
    """File name → schema, for every file of `schema/connector-protocol/`."""
    return {
        SERVER_TO_CONNECTOR_SCHEMA_FILE_NAME: _message_schema(
            SERVER_TO_CONNECTOR_ADAPTER,  # type: ignore[arg-type]
            name="server-to-connector",
            title="ServerToConnectorMessage",
            description="Any message the DMW server sends to a connector (dmw-connector/1).",
        ),
        CONNECTOR_TO_SERVER_SCHEMA_FILE_NAME: _message_schema(
            CONNECTOR_TO_SERVER_ADAPTER,  # type: ignore[arg-type]
            name="connector-to-server",
            title="ConnectorToServerMessage",
            description="Any message a connector sends to the DMW server (dmw-connector/1).",
        ),
    }


def schema_file_text(schema: dict[str, object]) -> str:
    """The exact bytes of a schema file: two-space indent, UTF-8, one trailing newline."""
    return json.dumps(schema, indent=2, ensure_ascii=False) + "\n"


def write_connector_protocol_schemas(schema_root: Path) -> list[Path]:
    """Write the schema files into `<schema_root>/connector-protocol/`; return their paths.
    Examples in its `examples/` folder are written by hand and left alone."""
    directory = schema_root / CONNECTOR_PROTOCOL_DIRECTORY_NAME
    directory.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for file_name, schema in connector_protocol_schemas().items():
        path = directory / file_name
        path.write_text(schema_file_text(schema), encoding="utf-8", newline="\n")
        written.append(path)
    return written
