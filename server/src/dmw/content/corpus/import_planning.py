"""Plan a corpus import against the current corpus version (FR-CORPUS-3). Pure.

The plan holds exactly the tree changes the import needs: a document whose serialised
bytes are unchanged keeps its blob and is not written, so unchanged documents keep their
hashes. Records match existing documents by key, so a document keeps its item ID.

Segments are cut by the corpus's rules, or taken from the records' own trees when the
segmentation's source is `input` (Q-31). A segmentation change re-cuts the documents not
in the import by the new rules; a change to `input` keeps their stored trees instead.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.corpus.import_input import ImportMode
from dmw.content.corpus.input_segments import input_segment_trees
from dmw.content.corpus.segmenter import prepare_segmentation, segment_text
from dmw.content.corpus.serialisation import CorpusManifest, serialise_document, serialise_manifest
from dmw.content.corpus.tree_layout import CORPUS_MANIFEST_PATH, document_path
from dmw.content.domain.documents import CorpusDocument
from dmw.content.domain.segmentation import SegmentSource
from dmw.content.versioning.ports import RemoveFile, WriteFile
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from dmw.content.corpus.import_input import CorpusImportRecord
    from dmw.content.corpus.segmenter import PreparedSegmentation
    from dmw.content.domain.segmentation import SegmentationConfiguration
    from dmw.content.versioning.ports import TreeChange
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId

_REPORTED_KEYS_MAXIMUM: Final = 20


@dataclass(frozen=True, slots=True)
class StoredCorpusDocument:
    """A document of the current corpus version, with the blob it is stored in."""

    document: CorpusDocument
    blob: GitObjectId

    @property
    def key(self) -> str:
        return self.document.key

    @property
    def item_id(self) -> ItemId:
        return self.document.item_id


@dataclass(frozen=True, slots=True)
class IndexedCorpusDocument:
    """Import identity only; bodies are needed only when resegmenting kept documents."""

    key: str
    item_id: ItemId
    blob: GitObjectId


type ImportDocument = StoredCorpusDocument | IndexedCorpusDocument


@dataclass(frozen=True, slots=True)
class CorpusState:
    """A corpus version as the importer needs it."""

    manifest: CorpusManifest
    documents: tuple[ImportDocument, ...]
    by_key: Mapping[str, ImportDocument] | None = None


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


def plan_corpus_import(  # noqa: PLR0913 - pure planner with injected identity and body reads
    current: CorpusState,
    request: CorpusImportRequest,
    *,
    blob_id_of: Callable[[bytes], GitObjectId],
    new_item_id: Callable[[], ItemId],
    maximum_segment_depth: int,
    read_document: Callable[[IndexedCorpusDocument], CorpusDocument] | None = None,
) -> CorpusImportPlan:
    segmentation = request.segmentation or current.manifest.segmentation
    segmentation_changed = segmentation != current.manifest.segmentation
    prepared_segmentation = prepare_segmentation(segmentation)
    given_trees = input_segment_trees(
        request.records, segmentation, maximum_segment_depth=maximum_segment_depth
    )
    stored_by_key = current.by_key
    if stored_by_key is None:
        stored_by_key = {stored.key: stored for stored in current.documents}
    planned = _PlannedDocuments(changes=[], added=[], modified=[], unchanged=[])
    for record in request.records:
        stored = stored_by_key.get(record.key)
        document = CorpusDocument(
            item_id=stored.item_id if stored is not None else new_item_id(),
            key=record.key,
            metadata=MappingProxyType(dict(record.metadata)),
            text=record.text,
            root_segment=(
                segment_text(record.text, prepared_segmentation)
                if given_trees is None
                else given_trees[record.key]
            ),
        )
        _plan_document(planned, document, stored, blob_id_of=blob_id_of)

    imported_keys = {record.key for record in request.records}
    kept = [stored for stored in current.documents if stored.key not in imported_keys]
    if request.mode is ImportMode.UPSERT and segmentation_changed:
        _check_kept_trees_fit(kept, segmentation, read_document)
    removed: list[ItemId] = []
    for stored in kept:
        if request.mode is ImportMode.REPLACE_ALL:
            removed.append(stored.item_id)
            planned.changes.append(RemoveFile(document_path(stored.item_id)))
        elif segmentation_changed and segmentation.source is SegmentSource.RULES:
            # Not in the input, but cut anew from its stored text by the new segmentation.
            resegmented = _resegmented(_document(stored, read_document), prepared_segmentation)
            _plan_document(planned, resegmented, stored, blob_id_of=blob_id_of)
        else:
            planned.unchanged.append(stored.item_id)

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
    stored: ImportDocument | None,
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


def _check_kept_trees_fit(
    kept: Sequence[ImportDocument],
    segmentation: SegmentationConfiguration,
    read_document: Callable[[IndexedCorpusDocument], CorpusDocument] | None,
) -> None:
    """A change to segments from the input keeps the stored trees of the documents not in
    the import; their top segment must have the new configuration's document type."""
    if segmentation.source is not SegmentSource.INPUT:
        return
    misfits = sorted(
        stored.key
        for stored in kept
        if _document(stored, read_document).root_segment.segment_type
        != segmentation.document_segment_type
    )
    if misfits:
        raise DmwError(
            ErrorCode.CORPUS_IMPORT_INVALID,
            f"{len(misfits)} document(s) not in this import keep their stored segments, whose "
            f"top segment is not '{segmentation.document_segment_type}'. Import them with "
            "segments too, or use the mode replace_all.",
            details={"keys": list(misfits[:_REPORTED_KEYS_MAXIMUM])},
        )


def _resegmented(document: CorpusDocument, segmentation: PreparedSegmentation) -> CorpusDocument:
    return CorpusDocument(
        item_id=document.item_id,
        key=document.key,
        metadata=document.metadata,
        text=document.text,
        root_segment=segment_text(document.text, segmentation),
    )


def _document(
    stored: ImportDocument,
    read: Callable[[IndexedCorpusDocument], CorpusDocument] | None,
) -> CorpusDocument:
    if isinstance(stored, StoredCorpusDocument):
        return stored.document
    if read is None:
        raise DmwError(ErrorCode.INTERNAL_ERROR, "An indexed import needs a document reader.")
    return read(stored)
