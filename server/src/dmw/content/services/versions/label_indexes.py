"""The label indexes of all collections, in memory (ADR-0033, built provisionally).

Derived data (ADR-0018): each index is folded from its collection's main-branch history and
the merge decisions, and caught up whenever it is read. A restart rebuilds it.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, final

from dmw.content.versions.label_history import LabelIndex

if TYPE_CHECKING:
    from dmw.kernel.ids import CollectionId


@final
class VersionLabelIndexes:
    __slots__ = ("_indexes", "_locks")

    def __init__(self) -> None:
        self._indexes: dict[CollectionId, LabelIndex] = {}
        self._locks: dict[CollectionId, asyncio.Lock] = {}

    def index(self, collection_id: CollectionId) -> LabelIndex:
        return self._indexes.setdefault(collection_id, LabelIndex())

    def lock(self, collection_id: CollectionId) -> asyncio.Lock:
        """One catch-up at a time per collection."""
        return self._locks.setdefault(collection_id, asyncio.Lock())

    def forget(self, collection_id: CollectionId) -> None:
        """Drop the index; the next read rebuilds it from the history."""
        self._indexes.pop(collection_id, None)
