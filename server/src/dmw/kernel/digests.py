"""The `sha256:<hex>` digest string every module writes for content it names by its bytes."""

from __future__ import annotations

import hashlib


def sha256_digest(content: bytes) -> str:
    """`sha256:` and the hexadecimal SHA-256 of `content`."""
    return f"sha256:{hashlib.sha256(content).hexdigest()}"
