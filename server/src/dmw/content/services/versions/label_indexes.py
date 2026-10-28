"""The label indexes of the most recently read collections, in memory (ADR-0033, built
provisionally).

Derived data (ADR-0018): each index is folded from its collection's main-branch history and
the merge decisions, and caught up whenever it is read. A restart rebuilds it, and so does
the next read of a collection whose index was dropped to keep the bound. The lock its
catch-ups take turns on is outside the bound: it lives while someone holds or waits for it.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Final, final

from dmw.content.versions.label_history import LabelIndex
from dmw.kernel.bounded_cache import BoundedCache
from dmw.kernel.keyed_locks import KeyedLocks

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.kernel.ids import CollectionId

MAXIMUM_INDEXED_COLLECTIONS: Final = 64
"""Ten people working at once (the scale target), each in a few collections."""


@final
class VersionLabelIndexes:
    __slots__ = ("_indexes", "_locks")

    def __init__(self) -> None:
        self._indexes: BoundedCache[CollectionId, LabelIndex] = BoundedCache(
            MAXIMUM_INDEXED_COLLECTIONS
        )
        self._locks = KeyedLocks()

    @asynccontextmanager
    async def held(self, collection_id: CollectionId) -> AsyncIterator[LabelIndex]:
        """The collection's index, caught up by this caller alone until it leaves."""
        async with self._locks.held(collection_id):
            yield self._indexes.get_or_build(collection_id, LabelIndex)
