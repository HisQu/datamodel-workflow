"""Export error metadata from its sole owner, the kernel registry (Q-51): the connector and the
web app generate their tables and cause types from it, so neither decides them again."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.json_forms import readable_json_bytes

if TYPE_CHECKING:
    from pathlib import Path


def error_codes_schema() -> dict[str, object]:
    """A schema whose constant values define every code's shared status, title and whether
    trying again helps; a code with typed details names its cause, defined under `$defs`."""
    causes = sorted(
        {code.value.cause for code in ErrorCode if code.value.cause is not None},
        key=lambda cause: cause.__name__,
    )
    definitions: dict[str, object] = {}
    for cause in causes:
        schema = cause.model_json_schema(ref_template="#/$defs/{model}")
        definitions.update(schema.pop("$defs", {}))
        definitions[cause.__name__] = schema
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:dmw:schema:error-codes:1",
        "title": "ErrorCodeSpecifications",
        "type": "object",
        "additionalProperties": False,
        "properties": {code.identifier: {"const": _specification(code)} for code in ErrorCode},
        "required": [code.identifier for code in ErrorCode],
        "$defs": dict(sorted(definitions.items())),
    }


def _specification(code: ErrorCode) -> dict[str, object]:
    specification: dict[str, object] = {
        "status": code.http_status.value,
        "title": code.title,
        "retry_helps": code.value.retry_helps,
    }
    if code.value.cause is not None:
        specification["cause"] = code.value.cause.__name__
    return specification


def write_error_codes_schema(schema_root: Path) -> Path:
    """Write the registry alongside the socket protocol schemas."""
    schema_root.mkdir(parents=True, exist_ok=True)
    path = schema_root / "error-codes.schema.json"
    path.write_bytes(readable_json_bytes(error_codes_schema()))
    return path
