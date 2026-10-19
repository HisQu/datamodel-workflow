"""The one byte form of every JSON file DMW writes into a repository (D-4).

UTF-8, sorted keys, two-space indent, non-ASCII characters as they are, one trailing
newline. So equal content always gives equal bytes and the same blob ID.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pydantic import JsonValue


def canonical_json_bytes(value: JsonValue) -> bytes:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    return f"{text}\n".encode()
