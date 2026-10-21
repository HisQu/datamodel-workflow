"""A bounded metadata-only comparison index for immutable corpus commit pairs."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock
from typing import TYPE_CHECKING

from dmw.content.corpus.segment_changes import ChangeCounts
from dmw.content.corpus.tree_layout import DOCUMENTS_DIRECTORY, item_id_of_document_path

if TYPE_CHECKING:
    from dmw.content.versioning.ports import FileChange, VersionStore
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId


@dataclass(frozen=True, slots=True)
class CorpusComparisonIndex:
    changes: tuple[FileChange, ...]
    counts: ChangeCounts


def comparison_index(
    store: VersionStore, base: GitObjectId, head: GitObjectId
) -> CorpusComparisonIndex:
    changes = tuple(
        sorted(
            (
                change
                for change in store.changed_files(base, head)
                if change.path.text.startswith(f"{DOCUMENTS_DIRECTORY.text}/")
            ),
            key=lambda change: item_id_of_document_path(change.path).value,
        )
    )
    counts = ChangeCounts.of(change.kind for change in changes)
    old_count = sum(1 for _ in store.iter_files(base, DOCUMENTS_DIRECTORY))
    return CorpusComparisonIndex(
        changes,
        ChangeCounts(
            counts.added,
            counts.modified,
            counts.removed,
            old_count - counts.modified - counts.removed,
        ),
    )


class CorpusReviewIndexes:
    def __init__(self, *, maximum_changes: int = 200_000, maximum_pairs: int = 4) -> None:
        self._maximum_changes = maximum_changes
        self._maximum_pairs = maximum_pairs
        self._pairs: OrderedDict[
            tuple[CollectionVersionRef, GitObjectId], CorpusComparisonIndex
        ] = OrderedDict()
        self._lock = Lock()

    def at(
        self, store: VersionStore, base: CollectionVersionRef, head: GitObjectId
    ) -> CorpusComparisonIndex:
        key = (base, head)
        with self._lock:
            known = self._pairs.get(key)
            if known is not None:
                self._pairs.move_to_end(key)
                return known
        index = comparison_index(store, base.commit, head)  # without the lock: it scans trees
        if len(index.changes) > self._maximum_changes:
            return index
        with self._lock:
            self._pairs[key] = index
            self._pairs.move_to_end(key)
            while (
                len(self._pairs) > self._maximum_pairs
                or sum(len(value.changes) for value in self._pairs.values()) > self._maximum_changes
            ):
                self._pairs.popitem(last=False)
        return index
