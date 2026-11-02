"""The JSON forms DMW writes (Q-133), the only code that calls `json.dumps`:

- `readable`: the layout for everything people read, stored files first;
- `rfc8785`: the JSON Canonicalization Scheme, the input of every digest over a JSON value
  (`sha256-jcs:`);
- `wire`: compact JSON for transport.

`rfc8785`'s names load on first use: its digest type needs pydantic, and the readable layout
loads on bare Python, as one of the gate's quick checks runs it (scripts/check_json_layout.py).
"""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms.readable import (
    READABLE_JSON_WIDTH,
    readable_json_bytes,
    readable_json_text,
)
from dmw.kernel.json_forms.wire import compact_json_text

if TYPE_CHECKING:
    from dmw.kernel.json_forms.rfc8785 import (
        JcsDigest,
        jcs_digest,
        jcs_text,
    )

_RFC8785_NAMES: Final = frozenset({"JcsDigest", "jcs_digest", "jcs_text"})

__all__ = [
    "READABLE_JSON_WIDTH",
    "JcsDigest",
    "compact_json_text",
    "jcs_digest",
    "jcs_text",
    "readable_json_bytes",
    "readable_json_text",
]


def __getattr__(name: str) -> object:
    if name in _RFC8785_NAMES:
        return getattr(import_module("dmw.kernel.json_forms.rfc8785"), name)
    message = f"module {__name__!r} has no attribute {name!r}"
    raise AttributeError(message)
