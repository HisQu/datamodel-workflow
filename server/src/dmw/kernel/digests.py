"""The `sha256:<hex>` digest string every module writes for content it names by its bytes."""

from __future__ import annotations

import hashlib


def sha256_hex(content: bytes) -> str:
    """The hexadecimal SHA-256 of `content`, as a release's and a crate's file lists give it."""
    return hashlib.sha256(content).hexdigest()


def sha256_digest(content: bytes) -> str:
    """`sha256:` and the hexadecimal SHA-256 of `content`."""
    return f"sha256:{sha256_hex(content)}"
