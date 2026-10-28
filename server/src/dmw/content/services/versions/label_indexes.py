"""The label indexes of the most recently read collections, in memory (ADR-0033, built
provisionally).

Derived data (ADR-0018): each index is folded from its collection's main-branch history and
the merge decisions, and caught up whenever it is read. A restart rebuilds it, and so does
the next read of a collection whose index was dropped to keep the bound.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, final

from dmw.content.versions.label_history import LabelIndex
from dmw.kernel.bounded_cache import BoundedCache

if TYPE_CHECKING:
    from dmw.kernel.ids import CollectionId

MAXIMUM_INDEXED_COLLECTIONS: Final = 64
"""Ten people working at once (the scale target), each in a few collections."""


@dataclass(slots=True)
class LabelIndexEntry:
    """A collection's index and the lock its catch-ups take turns on. They are dropped
    together, so an index is never caught up by two at once."""

    index: LabelIndex = field(default_factory=LabelIndex)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


@final
class VersionLabelIndexes:
    __slots__ = ("_entries",)

    def __init__(self) -> None:
        self._entries: BoundedCache[CollectionId, LabelIndexEntry] = BoundedCache(
            MAXIMUM_INDEXED_COLLECTIONS
        )

    def entry(self, collection_id: CollectionId) -> LabelIndexEntry:
        return self._entries.get_or_build(collection_id, LabelIndexEntry)
