"""The references a process definition makes in its structured fields (PG-5): the one reading
of what a definition depends on. Prose and code that mention a version are no dependency.
Discovery's reverse references and the versions a run reads both use it. Pure."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from pydantic import JsonValue

_REFERENCE: Final = re.compile(r"^[0-9a-f-]{36}@[0-9a-f]{40}$")
_PROSE_FIELDS: Final = frozenset({"text", "body", "code", "description", "instructions", "content"})


def structured_references(
    value: JsonValue, current: Mapping[str, str], path: str = ""
) -> Iterator[tuple[str, str]]:
    """Each `(path, <id>@<version>)` a definition names in structured fields: exact pins,
    and floating `item` IDs as `current` resolves them (none without it)."""
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else key
            if key == "item" and isinstance(child, str) and child in current:
                yield child_path, current[child]
            elif key not in _PROSE_FIELDS:
                yield from structured_references(child, current, child_path)
    elif isinstance(value, list):
        for number, child in enumerate(value):
            yield from structured_references(child, current, f"{path}[{number}]")
    elif isinstance(value, str) and _REFERENCE.fullmatch(value):
        yield path, value
