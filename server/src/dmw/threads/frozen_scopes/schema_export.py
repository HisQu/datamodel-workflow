"""C's frozen source scope descriptor as JSON Schema 2020-12 (C3-09): a tool input's value, which
the connector checks against it before it reads the scope's units. `dmw-export-schemas` writes
it to `schema/connector-protocol/` beside the messages, and the connector generates its type and
validator from it."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter

from dmw.threads.frozen_scopes.models import FrozenScope
from dmw.threads.protocol.schema_export import (
    CONNECTOR_PROTOCOL_DIRECTORY_NAME,
    connector_protocol_schema,
    schema_file_text,
)

if TYPE_CHECKING:
    from pathlib import Path

FROZEN_SOURCE_SCOPE_FILE_NAME: Final = "frozen-source-scope.schema.json"


def write_frozen_source_scope_schema(schema_root: Path) -> Path:
    path = schema_root / CONNECTOR_PROTOCOL_DIRECTORY_NAME / FROZEN_SOURCE_SCOPE_FILE_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    schema = connector_protocol_schema(
        TypeAdapter(FrozenScope),
        name="frozen-source-scope",
        title="FrozenSourceScope",
        description="A frozen source scope, as a tool input's value (dmw-source-scope/1).",
    )
    path.write_text(schema_file_text(schema), encoding="utf-8", newline="\n")
    return path
