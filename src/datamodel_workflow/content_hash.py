"""Exact content hashing without text or line-ending normalization."""

import hashlib
import json


def json_sha256(value: object) -> str:
    """Hash explicit JSON facts with the same canonical encoding across consumers."""
    return hashlib.sha256(json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")).hexdigest()


def utf8_sha256(text: str) -> str:
    """Hash the exact UTF-8 encoding; reject text containing lone surrogates."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
