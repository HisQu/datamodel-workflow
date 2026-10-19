"""Plan a corpus import against the current corpus version (FR-CORPUS-3). Pure.

The plan holds exactly the tree changes the import needs: a document whose serialised
bytes are unchanged keeps its blob and is not written, so unchanged documents keep their
hashes. Records match existing documents by key, so a document keeps its item ID.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content.corpus.import_input import ImportMode
from dmw.content.corpus.segmenter import prepare_segmentation, segment_text
from dmw.content.corpus.serialisation import CorpusManifest, serialise_document, serialise_manifest
from dmw.content.corpus.tree_layout import CORPUS_MANIFEST_PATH, document_path
from dmw.content.model.documents import CorpusDocument
from dmw.content.versioning.ports import RemoveFile, WriteFile

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from dmw.content.corpus.import_input import CorpusImportRecord
    from dmw.content.corpus.segmenter import PreparedSegmentation
    from dmw.content.model.segmentation import SegmentationConfiguration
    from dmw.content.versioning.ports import TreeChange
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId


@dataclass(frozen=True, slots=True)
class StoredCorpusDocument:
    """A document of the current corpus version, with the blob it is stored in."""

    document: CorpusDocument
    blob: GitObjectId


@dataclass(frozen=True, slots=True)
class CorpusState:
    """A corpus version as the importer needs it."""

    manifest: CorpusManifest
    documents: tuple[StoredCorpusDocument, ...]


@dataclass(frozen=True, slots=True)
class CorpusImportRequest:
    """What to import. `segmentation` `None` keeps the current configuration."""

    records: tuple[CorpusImportRecord, ...]
    mode: ImportMode
    segmentation: SegmentationConfiguration | None


@dataclass(frozen=True, slots=True)
class CorpusImportPlan:
    """The tree changes of one import, and what happens to each document."""

    changes: tuple[TreeChange, ...]
    added_item_ids: tuple[ItemId, ...]
    modified_item_ids: tuple[ItemId, ...]
    removed_item_ids: tuple[ItemId, ...]
    unchanged_item_ids: tuple[ItemId, ...]
    segmentation_changed: bool

    @property
    def has_changes(self) -> bool:
        return bool(self.changes)


@dataclass(frozen=True, slots=True)
class _PlannedDocuments:
    changes: list[TreeChange]
    added: list[ItemId]
    modified: list[ItemId]
    unchanged: list[ItemId]


def plan_corpus_import(
    current: CorpusState,
    request: CorpusImportRequest,
    *,
    blob_id_of: Callable[[bytes], GitObjectId],
    new_item_id: Callable[[], ItemId],
) -> CorpusImportPlan:
    segmentation = request.segmentation or current.manifest.segmentation
    segmentation_changed = segmentation != current.manifest.segmentation
    prepared_segmentation = prepare_segmentation(segmentation)
    stored_by_key: Mapping[str, StoredCorpusDocument] = MappingProxyType(
        {stored.document.key: stored for stored in current.documents}
    )
    planned = _PlannedDocuments(changes=[], added=[], modified=[], unchanged=[])
    for record in request.records:
        stored = stored_by_key.get(record.key)
        document = _document(
            item_id=stored.document.item_id if stored is not None else new_item_id(),
            record=record,
            segmentation=prepared_segmentation,
        )
        _plan_document(planned, document, stored, blob_id_of=blob_id_of)

    imported_keys = {record.key for record in request.records}
    removed: list[ItemId] = []
    for stored in current.documents:
        if stored.document.key in imported_keys:
            continue
        if request.mode is ImportMode.REPLACE_ALL:
            removed.append(stored.document.item_id)
            planned.changes.append(RemoveFile(document_path(stored.document.item_id)))
        elif segmentation_changed:
            # Not in the input, but cut anew from its stored text by the new segmentation.
            resegmented = _resegmented(stored.document, prepared_segmentation)
            _plan_document(planned, resegmented, stored, blob_id_of=blob_id_of)
        else:
            planned.unchanged.append(stored.document.item_id)

    if segmentation_changed:
        planned.changes.append(
            WriteFile(
                CORPUS_MANIFEST_PATH,
                serialise_manifest(
                    CorpusManifest(
                        collection_id=current.manifest.collection_id, segmentation=segmentation
                    )
                ),
            )
        )
    return CorpusImportPlan(
        changes=tuple(sorted(planned.changes, key=lambda change: change.path)),
        added_item_ids=tuple(planned.added),
        modified_item_ids=tuple(planned.modified),
        removed_item_ids=tuple(removed),
        unchanged_item_ids=tuple(planned.unchanged),
        segmentation_changed=segmentation_changed,
    )


def _plan_document(
    planned: _PlannedDocuments,
    document: CorpusDocument,
    stored: StoredCorpusDocument | None,
    *,
    blob_id_of: Callable[[bytes], GitObjectId],
) -> None:
    content = serialise_document(document)
    if stored is None:
        planned.added.append(document.item_id)
    elif blob_id_of(content) == stored.blob:
        planned.unchanged.append(document.item_id)
        return
    else:
        planned.modified.append(document.item_id)
    planned.changes.append(WriteFile(document_path(document.item_id), content))


def _document(
    *, item_id: ItemId, record: CorpusImportRecord, segmentation: PreparedSegmentation
) -> CorpusDocument:
    return CorpusDocument(
        item_id=item_id,
        key=record.key,
        metadata=MappingProxyType(dict(record.metadata)),
        text=record.text,
        root_segment=segment_text(record.text, segmentation),
    )


def _resegmented(document: CorpusDocument, segmentation: PreparedSegmentation) -> CorpusDocument:
    return CorpusDocument(
        item_id=document.item_id,
        key=document.key,
        metadata=document.metadata,
        text=document.text,
        root_segment=segment_text(document.text, segmentation),
    )
