"""Bounded import identities, never a retained corpus of text or segment trees.

Build once by streaming a version; advance from committed changes for seed chunks.
Keys include the collection and immutable commit, so concurrent imports still plan
against exactly their expected head. Eviction changes cost, never results.
"""

from __future__ import annotations

from collections import OrderedDict
from threading import Lock
from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content.corpus.corpus_repository import iter_document_versions, read_corpus_manifest
from dmw.content.corpus.import_planning import CorpusState, IndexedCorpusDocument
from dmw.content.corpus.serialisation import parse_document, parse_manifest
from dmw.content.corpus.tree_layout import (
    CORPUS_MANIFEST_PATH,
    document_path,
    item_id_of_document_path,
)
from dmw.content.versioning.ports import WriteFile

if TYPE_CHECKING:
    from dmw.content.corpus.import_planning import CorpusImportPlan, ImportDocument
    from dmw.content.corpus.serialisation import CorpusManifest
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.refs import CollectionVersionRef


class CorpusImportIndexes:
    def __init__(self, *, maximum_documents: int = 200_000, maximum_versions: int = 4) -> None:
        self._maximum_documents = maximum_documents
        self._maximum_versions = maximum_versions
        self._versions: OrderedDict[CollectionVersionRef, CorpusState] = OrderedDict()
        self._lock = Lock()

    def at(self, store: VersionStore, version: CollectionVersionRef) -> CorpusState:
        with self._lock:
            known = self._versions.get(version)
            if known is not None:
                self._versions.move_to_end(version)
                return known
        # Built without the lock: a cold corpus takes seconds and must not hold up imports
        # into other corpora. Two builders of one version build the same state.
        documents: dict[str, ImportDocument] = {
            entry.document.key: IndexedCorpusDocument(
                entry.document.key, entry.document.item_id, entry.reference.version
            )
            for entry in iter_document_versions(store, version)
        }
        state = self._state(read_corpus_manifest(store, version.commit), documents)
        with self._lock:
            self._remember(version, state)
        return state

    def advance(
        self,
        store: VersionStore,
        base: CollectionVersionRef,
        version: CollectionVersionRef,
        plan: CorpusImportPlan,
    ) -> None:
        """Remember `version`, committed from `base` by `plan`, if `base` is remembered."""
        with self._lock:
            previous = self._versions.get(base)
        if previous is None or previous.by_key is None:
            return
        removed = set(plan.removed_item_ids)
        documents = {
            key: entry for key, entry in previous.by_key.items() if entry.item_id not in removed
        }
        manifest = previous.manifest
        for change in plan.changes:
            if not isinstance(change, WriteFile):
                continue
            if change.path == CORPUS_MANIFEST_PATH:
                manifest = parse_manifest(change.content)
            else:
                document = parse_document(change.content)
                documents[document.key] = IndexedCorpusDocument(
                    document.key,
                    item_id_of_document_path(change.path),
                    store.blob_id_of(change.content),
                )
        state = self._state(manifest, documents)
        with self._lock:
            self._remember(version, state)

    @staticmethod
    def _state(manifest: CorpusManifest, documents: dict[str, ImportDocument]) -> CorpusState:
        ordered = tuple(sorted(documents.values(), key=lambda entry: document_path(entry.item_id)))
        return CorpusState(manifest, ordered, MappingProxyType(documents))

    def _remember(self, version: CollectionVersionRef, state: CorpusState) -> None:
        if len(state.documents) > self._maximum_documents:
            return
        self._versions[version] = state
        self._versions.move_to_end(version)
        while (
            len(self._versions) > self._maximum_versions
            or sum(len(state.documents) for state in self._versions.values())
            > self._maximum_documents
        ):
            self._versions.popitem(last=False)
