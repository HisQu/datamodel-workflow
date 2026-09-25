from __future__ import annotations

import json
import os
from typing import Any
from urllib.parse import parse_qsl, urlencode


def _parse_request_log_max_body_chars() -> int:
    try:
        return max(0, int(os.getenv("REQUEST_LOG_MAX_BODY_CHARS", "1000")))
    except ValueError:
        return 1000


REQUEST_LOG_MAX_BODY_CHARS = _parse_request_log_max_body_chars()
SENSITIVE_PATH_PREFIXES = ("/auth", "/api/corpus", "/api/connections", "/api/runners")

_REDACTED = "***REDACTED***"
_SENSITIVE_KEY_MARKERS = (
    "password",
    "token",
    "secret",
    "authorization",
    "api_key",
    "apikey",
)


def _is_sensitive_path(path: str) -> bool:
    return any(path.startswith(prefix) for prefix in SENSITIVE_PATH_PREFIXES)


def should_omit_request_body_logging(path: str) -> bool:
    return _is_sensitive_path(path)


def sanitize_validation_errors(errors: list[Any], path: str) -> list[Any]:
    """Pydantic inputs can contain the same private content as the request body."""
    if not _is_sensitive_path(path):
        return errors
    return [{key: value for key, value in error.items() if key not in {"input", "ctx"}}
            for error in errors]


def _is_sensitive_key(key: str) -> bool:
    lowered = key.strip().lower()
    if not lowered:
        return False
    return any(marker in lowered for marker in _SENSITIVE_KEY_MARKERS)


def _redact_json_value(value: Any) -> Any:
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, nested_value in value.items():
            if _is_sensitive_key(str(key)):
                redacted[key] = _REDACTED
            else:
                redacted[key] = _redact_json_value(nested_value)
        return redacted
    if isinstance(value, list):
        return [_redact_json_value(item) for item in value]
    return value


def _truncate(value: str) -> str:
    if len(value) <= REQUEST_LOG_MAX_BODY_CHARS:
        return value
    return f"{value[:REQUEST_LOG_MAX_BODY_CHARS]}...[truncated]"


def _sanitize_form_urlencoded_body(body_text: str) -> str:
    parsed = parse_qsl(body_text, keep_blank_values=True)
    redacted_pairs = []
    for key, value in parsed:
        if _is_sensitive_key(key):
            redacted_pairs.append((key, _REDACTED))
        else:
            redacted_pairs.append((key, value))
    return urlencode(redacted_pairs)


def sanitize_request_body_for_logging(
    body_bytes: bytes,
    *,
    path: str,
    content_type: str = "",
) -> str:
    if should_omit_request_body_logging(path):
        return "<omitted for sensitive route>"
    if not body_bytes:
        return ""

    body_text = body_bytes.decode("utf-8", errors="replace")
    normalized_content_type = (content_type or "").lower()

    if "application/json" in normalized_content_type:
        try:
            parsed = json.loads(body_text)
            redacted_payload = _redact_json_value(parsed)
            return _truncate(json.dumps(redacted_payload, ensure_ascii=True))
        except json.JSONDecodeError:
            return _truncate(body_text)

    if "application/x-www-form-urlencoded" in normalized_content_type:
        return _truncate(_sanitize_form_urlencoded_body(body_text))

    return _truncate(body_text)
