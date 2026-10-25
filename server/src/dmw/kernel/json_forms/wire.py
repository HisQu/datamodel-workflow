"""Compact JSON for transport: HTTP bodies, JSON-RPC and WebSocket frames, JSON Lines, log
lines, and JSON strings inside other text. No whitespace, text as it is, no NaN or infinity.

Not for digests (`rfc8785`) and not for what people read (`readable`).
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable


def compact_json_text(
    value: object, *, sort_keys: bool = False, default: Callable[[object], object] | None = None
) -> str:
    """`default` turns a value JSON has no form for into one it has, as in `json.dumps`."""
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=sort_keys,
        separators=(",", ":"),
        allow_nan=False,
        default=default,
    )
