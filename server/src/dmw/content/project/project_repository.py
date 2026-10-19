"""A project content repository, read and written through the version store. Synchronous.

Items resolve by their blob (`VersionRef`), like documents: a blob of another item, or one
that is not an item file, is "not found", never another item's content (D-2).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.model.canonical_json import canonical_json_bytes
from dmw.content.model.project_items import CompetencyQuestionVersion, RdfItemVersion
from dmw.content.project.competency_question_files import parse_competency_question
from dmw.content.project.item_kinds import (
    ITEM_KIND_LAYOUTS,
    PROJECT_CONTENT_MANIFEST_PATH,
    ItemLocation,
    item_location_of_path,
)
from dmw.content.versioning.branch_operations import commit_on_branch
from dmw.content.versioning.ports import WriteFile
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.content.model.project_items import ProjectItemVersion
    from dmw.content.project.rdf_item_files import RdfItemCodec
    from dmw.content.versioning.ports import (
        CommitDescription,
        ReferenceName,
        StoredFile,
        VersionStore,
        VersionStoreProvider,
    )
    from dmw.kernel.ids import CollectionId, ItemId
    from dmw.kernel.refs import GitObjectId, VersionRef

PROJECT_CONTENT_FORMAT: Final = "dmw-project-content/1"
_JSON_OBJECT_START: Final = b"{"


@dataclass(frozen=True, slots=True)
class StoredItemFile:
    location: ItemLocation
    file: StoredFile


def create_project_content_repository(
    provider: VersionStoreProvider,
    *,
    collection_id: CollectionId,
    main_branch: ReferenceName,
    description: CommitDescription,
) -> GitObjectId:
    """Create the repository with its first version: the manifest and no items."""
    store = provider.create(collection_id)
    manifest = canonical_json_bytes(
        {"format": PROJECT_CONTENT_FORMAT, "collection_id": str(collection_id)}
    )
    return commit_on_branch(
        store,
        branch=main_branch,
        expected_head=None,
        changes=[WriteFile(PROJECT_CONTENT_MANIFEST_PATH, manifest)],
        description=description,
    )


def list_item_files(store: VersionStore, commit: GitObjectId) -> list[StoredItemFile]:
    """Every item at the commit, by kind, then by item ID (creation order)."""
    item_files: list[StoredItemFile] = []
    for layout in ITEM_KIND_LAYOUTS.values():
        files = store.list_files(commit, layout.directory)
        located = [(item_location_of_path(stored.path), stored) for stored in files]
        item_files.extend(
            StoredItemFile(location=location, file=stored)
            for location, stored in sorted(
                ((location, stored) for location, stored in located if location is not None),
                key=lambda pair: pair[0].item_id.value,
            )
        )
    return item_files


def required_blob(store: VersionStore, blob: GitObjectId) -> bytes:
    content = store.read_blob(blob)
    if content is None:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            "A tree names a blob the repository does not have.",
            details={"blob": str(blob)},
        )
    return content


def read_item_version(
    store: VersionStore, reference: VersionRef, codec: RdfItemCodec
) -> ProjectItemVersion | None:
    """The item version a reference names, or `None`."""
    content = store.read_blob(reference.version)
    if content is None:
        return None
    try:
        return item_version_of(reference, content, codec)
    except DmwError as error:
        if error.code is ErrorCode.STORED_CONTENT_INVALID:
            return None
        raise


def item_version_of(
    reference: VersionRef, content: bytes, codec: RdfItemCodec
) -> ProjectItemVersion:
    """Parse an item file as the version `reference` names; `STORED_CONTENT_INVALID` if it
    is not an item file or belongs to another item."""
    if content.startswith(_JSON_OBJECT_START):
        stored_question = parse_competency_question(content)
        _require_same_item(stored_question.item_id, reference)
        return CompetencyQuestionVersion(reference=reference, content=stored_question.content)
    stored = codec.parse(content)
    _require_same_item(stored.header.item_id, reference)
    return RdfItemVersion(
        reference=reference,
        kind=stored.header.kind,
        name=stored.header.name,
        inference=stored.header.inference,
        turtle=content.decode(),
        triple_count=len(stored.graph.triples),
    )


def _require_same_item(stored_item_id: ItemId, reference: VersionRef) -> None:
    if stored_item_id != reference.item_id:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID, "The blob holds another item than the reference."
        )
