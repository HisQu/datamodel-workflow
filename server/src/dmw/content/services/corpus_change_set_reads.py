"""Paged corpus review reads: tree metadata first, blobs only for the selected page."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.content.corpus.segment_changes import ChangeCounts
from dmw.content.corpus.serialisation import parse_document
from dmw.content.corpus.tree_layout import (
    DOCUMENTS_DIRECTORY,
    document_path,
    item_id_of_document_path,
)
from dmw.content.model.documents import DocumentVersion, segment_paths
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.corpus.segment_changes import TextReplacement
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId


class DocumentChangeKind(StrEnum):
    ADDED = "added"
    MODIFIED = "modified"
    REMOVED = "removed"


@dataclass(frozen=True, slots=True)
class CorpusDocumentChange:
    change: DocumentChangeKind
    item_id: ItemId
    key: str
    characters: int
    segments: int
    """Existing summary count, including the document root."""
    metadata: Mapping[str, str]
    old_reference: VersionRef | None
    new_reference: VersionRef | None


@dataclass(frozen=True, slots=True)
class CorpusDocumentPage:
    documents: tuple[CorpusDocumentChange, ...]
    counts: ChangeCounts
    offset: int
    limit: int
    next_offset: int | None


def document_changes(
    store: VersionStore,
    base: GitObjectId,
    head: GitObjectId,
    *,
    offset: int,
    limit: int,
) -> CorpusDocumentPage:
    changes = sorted(
        (
            change
            for change in store.changed_files(base, head)
            if change.path.text.startswith(f"{DOCUMENTS_DIRECTORY.text}/")
        ),
        key=lambda change: item_id_of_document_path(change.path).value,
    )
    counts = ChangeCounts.of(change.kind for change in changes)
    old_count = len(store.list_files(base, DOCUMENTS_DIRECTORY))
    counts = ChangeCounts(
        counts.added, counts.modified, counts.removed, old_count - counts.modified - counts.removed
    )
    documents: list[CorpusDocumentChange] = []
    for change in changes[offset : offset + limit]:
        item_id = item_id_of_document_path(change.path)
        shown = change.new_blob if change.new_blob is not None else change.old_blob
        version = read_document(store, item_id, shown)
        if version is None:
            raise DmwError(ErrorCode.STORED_CONTENT_INVALID, "A changed document has no blob.")
        document = version.document
        documents.append(
            CorpusDocumentChange(
                DocumentChangeKind(change.kind.value),
                item_id,
                document.key,
                len(document.text),
                len(segment_paths(document.root_segment)) + 1,
                document.metadata,
                VersionRef(item_id, change.old_blob) if change.old_blob is not None else None,
                VersionRef(item_id, change.new_blob) if change.new_blob is not None else None,
            )
        )
    end = offset + limit
    return CorpusDocumentPage(
        tuple(documents), counts, offset, limit, end if end < len(changes) else None
    )


def document_pair(
    store: VersionStore,
    base: GitObjectId,
    head: GitObjectId,
    item_id: ItemId,
) -> tuple[DocumentVersion | None, DocumentVersion | None]:
    path = document_path(item_id)
    before, after = store.read_file(base, path), store.read_file(head, path)
    if before == after:
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "This document is not changed by the import.")
    return (
        read_document(store, item_id, before.blob if before is not None else None),
        read_document(store, item_id, after.blob if after is not None else None),
    )


def read_document(
    store: VersionStore,
    item_id: ItemId,
    blob: GitObjectId | None,
) -> DocumentVersion | None:
    if blob is None:
        return None
    content = store.read_blob(blob)
    if content is None:
        raise DmwError(ErrorCode.STORED_CONTENT_INVALID, "A changed document's blob is missing.")
    document = parse_document(content)
    if document.item_id != item_id:
        raise DmwError(ErrorCode.STORED_CONTENT_INVALID, "A document does not match its item path.")
    return DocumentVersion(VersionRef(item_id, blob), document)


@dataclass(frozen=True, slots=True)
class CorpusTextDiffPage:
    prefix_characters: int
    suffix_characters: int
    removed_characters: int
    added_characters: int
    removed: str
    added: str
    offset: int
    limit: int
    next_offset: int | None


def text_diff_page(diff: TextReplacement, *, offset: int, limit: int) -> CorpusTextDiffPage:
    end = offset + limit
    return CorpusTextDiffPage(
        diff.prefix_characters,
        diff.suffix_characters,
        diff.removed_characters,
        diff.added_characters,
        diff.removed[offset:end],
        diff.added[offset:end],
        offset,
        limit,
        end if end < max(diff.removed_characters, diff.added_characters) else None,
    )
