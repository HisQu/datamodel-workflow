"""The references a process definition makes in its structured fields (PG-5): the one reading
of what a definition depends on, and its one rewriting (`repinned`). Prose and code that
mention a version are no dependency. What a run executes (`ReferencePurpose.RUN`) is what the
versions a run reads, an upgrade's currentness and pin moves, the items a term change reaches
and a derivation read and move; discovery's reverse references and the process graph's
closure also read where an item comes from (`EVERY`). Pure."""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from enum import StrEnum
from typing import TYPE_CHECKING, Final, override

if TYPE_CHECKING:
    from pydantic import JsonValue

_REFERENCE: Final = re.compile(r"^[0-9a-f-]{36}@[0-9a-f]{40}$")
_PROSE_FIELDS: Final = frozenset({"text", "body", "code", "description", "instructions", "content"})
_LINEAGE_FIELDS: Final = frozenset({"derived_from", "kind_of"})
"""Where an item names the version it was derived from (P-16) or is a more specific kind of
(P-19): what it comes from, not what it runs."""


class ReferencePurpose(StrEnum):
    """Which exact references a reading names."""

    EVERY = "every"
    """Every exact version a structured field names, lineage included."""
    RUN = "run"
    """What a run executes: lineage (`derived_from`, `kind_of`) left out, so a derivation moves
    a consumer's pins without rewriting where it comes from (PK-12)."""


def structured_references(
    value: JsonValue,
    current: Mapping[str, str],
    path: str = "",
    *,
    purpose: ReferencePurpose = ReferencePurpose.EVERY,
) -> Iterator[tuple[str, str]]:
    """Each `(path, <id>@<version>)` a definition names in structured fields: exact pins,
    and floating `item` IDs as `current` resolves them (none without it)."""
    skipped = _skipped(purpose)
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else key
            if key == "item" and isinstance(child, str) and child in current:
                yield child_path, current[child]
            elif key not in skipped:
                yield from structured_references(child, current, child_path, purpose=purpose)
    elif isinstance(value, list):
        for number, child in enumerate(value):
            yield from structured_references(child, current, f"{path}[{number}]", purpose=purpose)
    elif isinstance(value, str) and _REFERENCE.fullmatch(value):
        yield path, value


def repinned(
    value: JsonValue,
    pins: Mapping[str, str],
    *,
    purpose: ReferencePurpose = ReferencePurpose.EVERY,
) -> JsonValue:
    """`value` with each exact pin `structured_references` reads for `purpose` replaced as
    `pins` maps it; prose, code and opaque `content` keep every mention of a version."""
    skipped = _skipped(purpose)
    if isinstance(value, dict):
        return {
            key: child if key in skipped else repinned(child, pins, purpose=purpose)
            for key, child in value.items()
        }
    if isinstance(value, list):
        return [repinned(child, pins, purpose=purpose) for child in value]
    if isinstance(value, str) and _REFERENCE.fullmatch(value):
        return pins.get(value, value)
    return value


def _skipped(purpose: ReferencePurpose) -> frozenset[str]:
    return _PROSE_FIELDS | _LINEAGE_FIELDS if purpose is ReferencePurpose.RUN else _PROSE_FIELDS


def floating_items(value: JsonValue) -> frozenset[str]:
    """The item IDs a definition's floating `item` selectors name in structured fields: what
    it reads as of a content version (W-5)."""
    return frozenset(
        text for _path, text in structured_references(value, _EVERY_ITEM) if "@" not in text
    )


class _EveryItemAsItself(Mapping[str, str]):
    """Resolves any floating ID to itself, so the one walk above names them all."""

    @override
    def __contains__(self, key: object) -> bool:
        return isinstance(key, str)

    @override
    def __getitem__(self, key: str) -> str:
        return key

    @override
    def __iter__(self) -> Iterator[str]:
        return iter(())

    @override
    def __len__(self) -> int:
        return 0


_EVERY_ITEM: Final = _EveryItemAsItself()
