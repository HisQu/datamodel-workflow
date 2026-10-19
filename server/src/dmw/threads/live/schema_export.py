"""The browser live socket's messages as JSON Schema 2020-12 (threads.md T-17), written to
`schema/thread-live/` by `dmw-export-schemas` next to the connector protocol."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter

from dmw.threads.connector_hub.protocol.schema_export import (
    JSON_SCHEMA_DIALECT,
    schema_file_text,
    without_openapi_discriminators,
)
from dmw.threads.live.messages import BrowserToServerMessage, ServerToBrowserMessage

if TYPE_CHECKING:
    from pathlib import Path

THREAD_LIVE_DIRECTORY_NAME: Final = "thread-live"
BROWSER_TO_SERVER_FILE_NAME: Final = "browser-to-server.schema.json"
SERVER_TO_BROWSER_FILE_NAME: Final = "server-to-browser.schema.json"
_SCHEMA_ID_PREFIX: Final = "urn:dmw:schema:thread-live:1:"


def _schema(
    adapter: TypeAdapter[object], *, name: str, title: str, description: str
) -> dict[str, object]:
    schema = without_openapi_discriminators(adapter.json_schema(mode="validation"))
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


def thread_live_schemas() -> dict[str, dict[str, object]]:
    return {
        BROWSER_TO_SERVER_FILE_NAME: _schema(
            TypeAdapter(BrowserToServerMessage),
            name="browser-to-server",
            title="BrowserToServerMessage",
            description="Any message a browser sends on GET /threads/live.",
        ),
        SERVER_TO_BROWSER_FILE_NAME: _schema(
            TypeAdapter(ServerToBrowserMessage),
            name="server-to-browser",
            title="ServerToBrowserMessage",
            description="Any message the DMW server sends on GET /threads/live.",
        ),
    }


def write_thread_live_schemas(schema_root: Path) -> list[Path]:
    directory = schema_root / THREAD_LIVE_DIRECTORY_NAME
    directory.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for file_name, schema in thread_live_schemas().items():
        path = directory / file_name
        path.write_text(schema_file_text(schema), encoding="utf-8", newline="\n")
        written.append(path)
    return written
