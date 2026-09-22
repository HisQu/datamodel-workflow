"""Exact content hashing without text or line-ending normalization."""

import hashlib


def utf8_sha256(text: str) -> str:
    """Hash the exact UTF-8 encoding; reject text containing lone surrogates."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
