"""Byte forms that stored identities were computed over, frozen until a versioned migration.

Each form below is the input of a digest or version ID that is stored, signed or compared
across processes. Changing a form would orphan what is stored, so these stay byte for byte
as they were when Q-133 was decided (2026-10-25), whatever the readable layout does. Their
migration to RFC 8785 (and, for item files, to the readable layout) waits for Johannes's
decision after the batch MVP sign-off. New digests use `rfc8785.jcs_digest`; new files
use `readable.readable_json_bytes`.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pydantic import JsonValue


def legacy_sorted_indent_json_bytes(value: JsonValue) -> bytes:
    """Sorted keys, two-space indent with every member on its own line, text as it is, one
    trailing newline (D-4). The Git blob ID of an item file in a content repository is the
    item's version, which pins name; corpus imports and item edits call a file unchanged
    when its blob is. `content_digest` (PS-10) hashes the same form."""
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    return f"{text}\n".encode()


def legacy_sorted_compact_ascii_json_bytes(value: JsonValue) -> bytes:
    """Sorted keys, no whitespace, non-ASCII as `\\u` escapes, Python's float text: the
    batch plan's `scope_digest` and an ABox batch's `plan_digest`, and an assembled vita's
    `digest`."""
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def legacy_sorted_compact_json_bytes(value: JsonValue) -> bytes:
    """Sorted keys, no whitespace, text as it is, Python's float text: a thread entry's
    `payload_digest`, which an idempotent write must repeat."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
