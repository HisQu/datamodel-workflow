"""The connector protocol as JSON Schema 2020-12, exported from the Pydantic models.

The models are the source of truth (ADR-0011). The connector generates its types from
these files and validates every inbound message against them at runtime; CI fails when
the committed files differ from a fresh export.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter

from dmw.kernel.json_forms import readable_json_bytes
from dmw.threads.protocol.codec import (
    CONNECTOR_TO_SERVER_ADAPTER,
    SERVER_TO_CONNECTOR_ADAPTER,
)
from dmw.threads.protocol.run_files import RunFile, StagedFile
from dmw.threads.protocol.tool_runs import FileContentsPage, FileSetPage

if TYPE_CHECKING:
    from pathlib import Path

CONNECTOR_PROTOCOL_DIRECTORY_NAME: Final = "connector-protocol"
SERVER_TO_CONNECTOR_SCHEMA_FILE_NAME: Final = "server-to-connector.schema.json"
CONNECTOR_TO_SERVER_SCHEMA_FILE_NAME: Final = "connector-to-server.schema.json"
JSON_SCHEMA_DIALECT: Final = "https://json-schema.org/draft/2020-12/schema"
_SCHEMA_ID_PREFIX: Final = "urn:dmw:schema:connector-protocol:1:"


def without_openapi_discriminators(schema: object) -> object:
    """Drop Pydantic's OpenAPI `discriminator` objects: they are no JSON Schema 2020-12
    keyword, and validators such as Ajv reject them in strict mode. Each union member
    still names its `type` (or `kind`) with `const`, so `oneOf` selects exactly one."""
    if isinstance(schema, dict):
        return {
            key: without_openapi_discriminators(value)
            for key, value in schema.items()
            if not (key == "discriminator" and isinstance(value, dict) and "propertyName" in value)
        }
    if isinstance(schema, list):
        return [without_openapi_discriminators(value) for value in schema]
    return schema


def connector_protocol_schema(
    adapter: TypeAdapter[object], *, name: str, title: str, description: str
) -> dict[str, object]:
    """One file of `schema/connector-protocol/`: the adapter's schema with its ID and title."""
    schema = without_openapi_discriminators(adapter.json_schema(mode="validation", by_alias=True))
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
        SERVER_TO_CONNECTOR_SCHEMA_FILE_NAME: connector_protocol_schema(
            SERVER_TO_CONNECTOR_ADAPTER,  # type: ignore[arg-type]
            name="server-to-connector",
            title="ServerToConnectorMessage",
            description="Any message the DMW server sends to a connector (dmw-connector/1).",
        ),
        CONNECTOR_TO_SERVER_SCHEMA_FILE_NAME: connector_protocol_schema(
            CONNECTOR_TO_SERVER_ADAPTER,  # type: ignore[arg-type]
            name="connector-to-server",
            title="ConnectorToServerMessage",
            description="Any message a connector sends to the DMW server (dmw-connector/1).",
        ),
        "file-set-page.schema.json": connector_protocol_schema(
            TypeAdapter(FileSetPage),
            name="file-set-page",
            title="FileSetPage",
            description="One page of a file set's listing (tool_runs/2).",
        ),
        "file-contents-page.schema.json": connector_protocol_schema(
            TypeAdapter(FileContentsPage),
            name="file-contents-page",
            title="FileContentsPage",
            description="Files of a file set, base64, in the order asked (tool_runs/2).",
        ),
        "run-file.schema.json": connector_protocol_schema(
            TypeAdapter(RunFile),
            name="run-file",
            title="RunFile",
            description="run.json, which the connector writes into a run folder (dmw-run/1).",
        ),
        "staged-file.schema.json": connector_protocol_schema(
            TypeAdapter(StagedFile),
            name="staged-file",
            title="StagedFile",
            description="One line of a staged file set's listing under listings/ (dmw-run/1).",
        ),
    }


def schema_file_text(schema: dict[str, object]) -> str:
    """The exact text of a schema file: the readable layout (Q-133)."""
    return readable_json_bytes(schema).decode()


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
