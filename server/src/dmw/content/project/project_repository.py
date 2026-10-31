"""A project content repository, read and written through the version store. Synchronous.

Items resolve by their blob (`VersionRef`), like documents: a blob of another item, or one
that is not an item file, is "not found", never another item's content (D-2).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.domain.canonical_json import canonical_json_bytes
from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.steps import StepContent
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import (
    ITEM_KIND_LAYOUTS,
    PROJECT_CONTENT_MANIFEST_PATH,
    ItemLocation,
    ProjectItemKind,
    item_location_of_path,
)
from dmw.content.versioning.blob_reads import required_blob
from dmw.content.versioning.branch_operations import commit_on_branch
from dmw.content.versioning.ports import WriteFile
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content.domain.project_items import ProjectItemVersion
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.versioning.ports import (
        CommitDescription,
        ReferenceName,
        StoredFile,
        VersionStore,
        VersionStoreProvider,
    )
    from dmw.kernel.ids import CollectionId, ItemId
    from dmw.kernel.refs import GitObjectId

PROJECT_CONTENT_FORMAT: Final = "dmw-project-content/1"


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


def held_derivations(
    store: VersionStore, commit: GitObjectId, codec: ItemFileCodec
) -> dict[VersionRef, tuple[VersionRef, ...]]:
    """The Workflows and steps at the commit, by each exact version they record deriving
    from (P-16): which of the project's items are copies of which version."""
    found: dict[VersionRef, list[VersionRef]] = {}
    for item_file in list_item_files(store, commit):
        if item_file.location.kind not in {ProjectItemKind.WORKFLOW, ProjectItemKind.STEP}:
            continue
        reference = VersionRef(item_id=item_file.location.item_id, version=item_file.file.blob)
        version = read_item_version(store, reference, codec)
        content = version.content if isinstance(version, ProcessItemVersion) else None
        sources = (
            content.derived_from_workflows
            if isinstance(content, WorkflowContent)
            else content.derived_from_steps
            if isinstance(content, StepContent)
            else ()
        )
        for source in sources:
            found.setdefault(source, []).append(reference)
    return {source: tuple(copies) for source, copies in found.items()}


def ontology_module_files(store: VersionStore, commit: GitObjectId) -> dict[ItemId, bytes]:
    """Every ontology module file at the commit, by item."""
    return {
        reference.item_id: content
        for reference, content in ontology_module_versions(store, commit).items()
    }


def ontology_module_versions(store: VersionStore, commit: GitObjectId) -> dict[VersionRef, bytes]:
    """Every ontology module file at the commit, by the exact version it is, in item ID
    order (creation order), as `list_item_files` lists them."""
    layout = ITEM_KIND_LAYOUTS[ProjectItemKind.ONTOLOGY_MODULE]
    files = (
        (item_location_of_path(stored.path), stored)
        for stored in store.list_files(commit, layout.directory)
    )
    located = sorted(
        ((location, stored) for location, stored in files if location is not None),
        key=lambda pair: pair[0].item_id.value,
    )
    return {
        VersionRef(item_id=location.item_id, version=stored.blob): required_blob(store, stored.blob)
        for location, stored in located
    }


def read_item_version(
    store: VersionStore, reference: VersionRef, codec: ItemFileCodec
) -> ProjectItemVersion | None:
    """The item version a reference names, or `None`."""
    return item_version_from(store.read_blob, reference, codec)


def item_version_from(
    read_blob: Callable[[GitObjectId], bytes | None], reference: VersionRef, codec: ItemFileCodec
) -> ProjectItemVersion | None:
    """The item version a reference names, its blob read from wherever `read_blob` looks;
    `None` if it finds none, or the blob is no item file."""
    content = read_blob(reference.version)
    if content is None:
        return None
    try:
        return codec.item_version(reference, content)
    except DmwError as error:
        if error.code is ErrorCode.STORED_CONTENT_INVALID:
            return None
        raise
