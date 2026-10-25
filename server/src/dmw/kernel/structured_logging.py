"""Structured JSON logs with the request ID on every line (architecture §7, Observability).

One line per record on standard output:

    {"timestamp": "...", "level": "info", "logger": "dmw.api", "message": "...",
     "request_id": "...", "fields": {...}, "exception": "..."}

Structured facts go in `fields`, passed with `extra=log_fields(...)`. Field names that may
hold secrets or prompt text (see `REDACTED_FIELD_NAME_PARTS`) are replaced by
`[redacted]`, at any depth. This is a safety net: never log secrets or prompt bodies, and
never put them in a log message.
"""

from __future__ import annotations

import logging
import sys
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final, override

from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from pydantic import JsonValue

    from dmw.kernel.config import LoggingSettings
    from dmw.kernel.ids import RequestId

REDACTED_VALUE: Final = "[redacted]"
REDACTED_FIELD_NAME_PARTS: Final = (
    "password",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "credential",
    "connection_url",
    "prompt",
)
"""A field whose lowercase name contains any of these is redacted."""

_FIELDS_RECORD_ATTRIBUTE: Final = "dmw_fields"

_current_request_id: ContextVar[RequestId | None] = ContextVar("dmw_request_id", default=None)


@contextmanager
def bound_request_id(request_id: RequestId) -> Iterator[None]:
    """Tag every log line written inside this block (in this task) with `request_id`."""
    token = _current_request_id.set(request_id)
    try:
        yield
    finally:
        _current_request_id.reset(token)


def log_fields(**fields: JsonValue) -> dict[str, object]:
    """Structured facts for one log call: `logger.info("...", extra=log_fields(a=1))`."""
    return {_FIELDS_RECORD_ATTRIBUTE: fields}


def redact(fields: Mapping[str, JsonValue]) -> dict[str, JsonValue]:
    """A copy of `fields` with every sensitive field replaced, at any depth."""
    return {name: _redact_value(name, value) for name, value in fields.items()}


def _redact_value(name: str, value: JsonValue) -> JsonValue:
    lowercase_name = name.lower()
    if any(part in lowercase_name for part in REDACTED_FIELD_NAME_PARTS):
        return REDACTED_VALUE
    if isinstance(value, dict):
        return redact(value)
    if isinstance(value, list):
        return [_redact_value(name, element) for element in value]
    return value


class JsonLogFormatter(logging.Formatter):
    """Formats a record as one JSON object; see the module docstring for the shape."""

    @override
    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, JsonValue] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
        }
        request_id = _current_request_id.get()
        if request_id is not None:
            entry["request_id"] = str(request_id)
        fields: object = getattr(record, _FIELDS_RECORD_ATTRIBUTE, None)
        if isinstance(fields, dict):
            entry["fields"] = redact(fields)
        if record.exc_info is not None and record.exc_info[0] is not None:
            entry["exception"] = self.formatException(record.exc_info)
        return compact_json_text(entry, default=str)


def configure_logging(settings: LoggingSettings) -> None:
    """Send all records, including those of libraries, as JSON lines to standard output."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLogFormatter())
    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(settings.level.value.upper())
