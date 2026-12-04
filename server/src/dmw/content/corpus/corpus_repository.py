"""A corpus repository, read and written through the version store. Synchronous.

Writes commit on the main branch with compare-and-swap (D-5); reads resolve exact
versions: a document by its blob (`VersionRef`), or by its item at a commit.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Final

from dmw.content.corpus.import_planning import (
    CorpusState,
    IndexedCorpusDocument,
    StoredCorpusDocument,
)
from dmw.content.corpus.serialisation import (
    CorpusManifest,
    parse_document,
    parse_manifest,
    serialise_manifest,
)
from dmw.content.corpus.tree_layout import (
    CORPUS_MANIFEST_PATH,
    DOCUMENTS_DIRECTORY,
    document_path,
    item_id_of_document_path,
)
from dmw.content.domain.documents import (
    DocumentListing,
    DocumentListingEntry,
    DocumentVersion,
)
from dmw.content.search.ports import IndexedDocument
from dmw.content.versioning.blob_reads import required_blob
from dmw.content.versioning.branch_operations import commit_on_branch
from dmw.content.versioning.ports import StoredFile, WriteFile
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.content.corpus.import_planning import CorpusImportPlan
    from dmw.content.domain.documents import CorpusDocument
    from dmw.content.domain.segmentation import SegmentationConfiguration
    from dmw.content.versioning.ports import (
        CommitDescription,
        ReferenceName,
        VersionStore,
        VersionStoreProvider,
    )
    from dmw.kernel.ids import CollectionId, ItemId
    from dmw.kernel.refs import GitObjectId


def create_corpus_repository(
    provider: VersionStoreProvider,
    *,
    collection_id: CollectionId,
    main_branch: ReferenceName,
    segmentation: SegmentationConfiguration,
    description: CommitDescription,
) -> GitObjectId:
    """Create the repository with its first version: the manifest and no documents."""
    store = provider.create(collection_id)
    manifest = CorpusManifest(collection_id=collection_id, segmentation=segmentation)
    return commit_on_branch(
        store,
        branch=main_branch,
        expected_head=None,
        changes=[WriteFile(CORPUS_MANIFEST_PATH, serialise_manifest(manifest))],
        description=description,
    )


def read_corpus_manifest(store: VersionStore, commit: GitObjectId) -> CorpusManifest:
    """The manifest of one corpus version: its collection ID and segmentation."""
    manifest_file = store.read_file(commit, CORPUS_MANIFEST_PATH)
    if manifest_file is None:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            "A corpus version has no corpus.json.",
            details={"commit": str(commit)},
        )
    return parse_manifest(required_blob(store, manifest_file.blob))


def read_corpus_state(store: VersionStore, commit: GitObjectId) -> CorpusState:
    """The manifest and every document of one corpus version."""
    manifest = read_corpus_manifest(store, commit)
    documents = tuple(
        StoredCorpusDocument(
            document=_parse_document_file(store, stored_file), blob=stored_file.blob
        )
        for stored_file in store.list_files(commit, DOCUMENTS_DIRECTORY)
    )
    return CorpusState(manifest=manifest, documents=documents)


def read_indexed_document(store: VersionStore, entry: IndexedCorpusDocument) -> CorpusDocument:
    return _parse_document_file(store, StoredFile(document_path(entry.item_id), entry.blob))


def commit_corpus_import(
    store: VersionStore,
    *,
    main_branch: ReferenceName,
    expected_head: GitObjectId,
    plan: CorpusImportPlan,
    description: CommitDescription,
) -> GitObjectId:
    """Commit the planned changes, if `main` is still where the plan was made."""
    return commit_on_branch(
        store,
        branch=main_branch,
        expected_head=expected_head,
        changes=plan.changes,
        description=description,
    )


def read_document_version(store: VersionStore, reference: VersionRef) -> DocumentVersion | None:
    """The document version a reference names, or `None`.

    A blob of another item, or one that is not a document, is `None` too: the reference
    names an item, so it never opens a different item's text.
    """
    content = store.read_blob(reference.version)
    if content is None:
        return None
    try:
        document = parse_document(content)
    except DmwError as error:
        if error.code is ErrorCode.STORED_CONTENT_INVALID:
            return None
        raise
    if document.item_id != reference.item_id:
        return None
    return DocumentVersion(reference=reference, document=document)


def read_document_in_version(
    store: VersionStore, *, commit: GitObjectId, item_id: ItemId
) -> DocumentVersion | None:
    stored_file = store.read_file(commit, document_path(item_id))
    if stored_file is None:
        return None
    document = _parse_document_file(store, stored_file)
    return DocumentVersion(
        reference=VersionRef(item_id=item_id, version=stored_file.blob), document=document
    )


def document_reference_in_version(
    store: VersionStore, *, commit: GitObjectId, item_id: ItemId
) -> VersionRef | None:
    """The reference of a document in one corpus version, or `None` if the version has
    no such document. Reads the tree only: the path follows from the item ID (D-3)."""
    stored_file = store.read_file(commit, document_path(item_id))
    if stored_file is None:
        return None
    return VersionRef(item_id=item_id, version=stored_file.blob)


def list_documents(
    store: VersionStore, *, corpus_version: CollectionVersionRef, offset: int, limit: int
) -> DocumentListing:
    """One page of documents in creation order; reads only the page's files."""
    stored_files = sorted(
        store.list_files(corpus_version.commit, DOCUMENTS_DIRECTORY),
        key=lambda stored_file: item_id_of_document_path(stored_file.path).value,
    )
    page = stored_files[offset : offset + limit]
    entries = tuple(
        DocumentListingEntry(
            key=_parse_document_file(store, stored_file).key,
            reference=VersionRef(
                item_id=item_id_of_document_path(stored_file.path), version=stored_file.blob
            ),
        )
        for stored_file in page
    )
    return DocumentListing(
        corpus_version=corpus_version,
        documents=entries,
        total_document_count=len(stored_files),
    )


def document_references(store: VersionStore, version: CollectionVersionRef) -> Iterator[VersionRef]:
    """Every document's reference in one corpus version, from the tree alone: no body is
    read, because a document's version is the blob of its file (D-3)."""
    for stored in store.iter_files(version.commit, DOCUMENTS_DIRECTORY):
        yield VersionRef(item_id=item_id_of_document_path(stored.path), version=stored.blob)


DOCUMENT_FILE_BATCH_BYTES: Final = 4 * 1024 * 1024
"""About how much of a corpus's files one read holds (F162; Sol r1 P1): a whole corpus is read
in batches of this size, never all at once."""


def read_document_files(
    store: VersionStore,
    references: Iterator[VersionRef],
    batch_bytes: int = DOCUMENT_FILE_BATCH_BYTES,
) -> list[tuple[VersionRef, bytes]]:
    """The next documents' stored files, each blob read as it is, in the order named, until
    they hold `batch_bytes` (so a larger file comes alone); `STORED_CONTENT_INVALID` if one is
    missing. Empty once `references` is."""
    files: list[tuple[VersionRef, bytes]] = []
    held = 0
    for reference in references:
        content = store.read_blob(reference.version)
        if content is None:
            raise DmwError(
                ErrorCode.STORED_CONTENT_INVALID,
                "A document file of the corpus version is missing.",
                details={"reference": str(reference)},
            )
        files.append((reference, content))
        held += len(content)
        if held >= batch_bytes:
            break
    return files


def iter_document_versions(
    store: VersionStore, version: CollectionVersionRef
) -> Iterator[DocumentVersion]:
    """One exact document at a time, with no complete file list or retained bodies."""
    for stored in store.iter_files(version.commit, DOCUMENTS_DIRECTORY):
        yield DocumentVersion(
            reference=VersionRef(
                item_id=item_id_of_document_path(stored.path), version=stored.blob
            ),
            document=_parse_document_file(store, stored),
        )


def indexed_documents(store: VersionStore, commit: GitObjectId) -> list[IndexedDocument]:
    """Every document file of a corpus version, read only when the search index needs it."""
    return [
        IndexedDocument(
            blob=stored_file.blob, read=partial(_parse_document_file, store, stored_file)
        )
        for stored_file in store.list_files(commit, DOCUMENTS_DIRECTORY)
    ]


def _parse_document_file(store: VersionStore, stored_file: StoredFile) -> CorpusDocument:
    document = parse_document(required_blob(store, stored_file.blob))
    if document_path(document.item_id) != stored_file.path:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            "A document file is not at the path its item ID gives.",
            details={"repository_path": stored_file.path.text},
        )
    return document
