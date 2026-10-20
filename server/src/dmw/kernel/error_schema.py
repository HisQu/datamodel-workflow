"""Export error metadata from its sole owner, the kernel registry (Q-51)."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from dmw.kernel.errors import ErrorCode

if TYPE_CHECKING:
    from pathlib import Path


def error_codes_schema() -> dict[str, object]:
    """A schema whose constant values define every code's shared status and title."""
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:dmw:schema:error-codes:1",
        "title": "ErrorCodeSpecifications",
        "type": "object",
        "additionalProperties": False,
        "properties": {
            code.identifier: {"const": {"status": code.http_status.value, "title": code.title}}
            for code in ErrorCode
        },
        "required": [code.identifier for code in ErrorCode],
    }


def write_error_codes_schema(schema_root: Path) -> Path:
    """Write the registry alongside the socket protocol schemas."""
    schema_root.mkdir(parents=True, exist_ok=True)
    path = schema_root / "error-codes.schema.json"
    path.write_text(
        json.dumps(error_codes_schema(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return path
