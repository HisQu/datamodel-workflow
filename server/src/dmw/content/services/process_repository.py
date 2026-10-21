"""Synchronous reads of process items in one project content repository, for the process
item service's worker threads (processes.md P-5, P-12, P-13)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter, ValidationError

from dmw.content.model.project_items import ProcessItemVersion
from dmw.content.process.bindings import ModuleKind
from dmw.content.process.definition_checks import (
    DefinitionContext,
    DefinitionProblem,
    ResolvedItem,
    definition_problems,
)
from dmw.content.process.definition_files import PROCESS_CONTENT_TYPES
from dmw.content.process.vocabulary_types import class_parents
from dmw.content.project.item_contents import ItemContent
from dmw.content.project.item_kinds import item_paths
from dmw.content.project.project_repository import ontology_module_files
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.vocabulary_types import ClassParents
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId, VersionRef

MAXIMUM_REVIEWED_HISTORY: Final = 100_000
"""Commits of `main` searched for a version; beyond it a version counts as not reviewed."""
_ITEM_CONTENT_ADAPTER: Final = TypeAdapter[ItemContent](ItemContent)


def read_definition(
    store: VersionStore, codec: ItemFileCodec, reference: VersionRef
) -> ProcessContent | None:
    """The process definition a reference names, or `None` (no such blob, another kind,
    or not a definition)."""
    resolved = resolve_item(store, codec, reference)
    return resolved.definition if resolved is not None else None


def resolve_item(
    store: VersionStore, codec: ItemFileCodec, reference: VersionRef
) -> ResolvedItem | None:
    content = store.read_blob(reference.version)
    if content is None:
        return None
    try:
        version = codec.item_version(reference, content)
    except DmwError as error:
        if error.code is ErrorCode.STORED_CONTENT_INVALID:
            return None
        raise
    definition = version.content if isinstance(version, ProcessItemVersion) else None
    return ResolvedItem(kind=version.kind, definition=definition)


def item_exists(
    store: VersionStore, commit: GitObjectId, kind: ProjectItemKind, item_id: ItemId
) -> bool:
    return any(store.read_file(commit, path) is not None for path in item_paths(kind, item_id))


def is_reviewed(
    store: VersionStore, main_head: GitObjectId, kind: ProjectItemKind, reference: VersionRef
) -> bool:
    """Whether the version is in `main`'s tree at its head or at an earlier commit of its
    first-parent history: merged by curators at some point (P-5)."""
    paths = item_paths(kind, reference.item_id)
    for commit in store.first_parent_history(main_head, MAXIMUM_REVIEWED_HISTORY):
        for path in paths:
            stored = store.read_file(commit.commit, path)
            if stored is not None and stored.blob == reference.version:
                return True
    return False


def merge_that_introduced(
    store: VersionStore, main_head: GitObjectId, kind: ProjectItemKind, reference: VersionRef
) -> GitObjectId | None:
    """The oldest commit of `main`'s first-parent history in the unbroken run, from the
    newest, whose tree holds this version: the merge that brought it (P-13). `None` if
    `main` never held it."""
    paths = item_paths(kind, reference.item_id)
    introduced: GitObjectId | None = None
    for commit in store.first_parent_history(main_head, MAXIMUM_REVIEWED_HISTORY):
        holds = any(
            (stored := store.read_file(commit.commit, path)) is not None
            and stored.blob == reference.version
            for path in paths
        )
        if holds:
            introduced = commit.commit
        elif introduced is not None:
            break
    return introduced


def validation_problems(  # noqa: PLR0913 - the content, then keyword-only reads
    raw_content: JsonValue,
    *,
    store: VersionStore | None,
    main_head: GitObjectId | None,
    codec: ItemFileCodec,
    catalogue: StepCatalogue,
    item_id: ItemId,
    module: ModuleKind = ModuleKind.PROJECT,
) -> list[DefinitionProblem]:
    """Every problem saving `raw_content` as item `item_id` on top of `main` would report:
    its shape, its size limits and the cross-item rules (W-12, P-12). With no repository
    yet, every cross-item reference is missing. Writes nothing."""
    try:
        content = _ITEM_CONTENT_ADAPTER.validate_python(raw_content)
    except ValidationError as error:
        return [
            DefinitionProblem(
                ".".join(["content", *(str(part) for part in problem["loc"])]), problem["msg"]
            )
            for problem in error.errors(include_url=False, include_input=False)
        ]
    try:
        codec.serialise(item_id, content)
    except DmwError as error:
        return [DefinitionProblem("content", error.message)]
    if not isinstance(content, PROCESS_CONTENT_TYPES):
        return []
    context = DefinitionContext(
        resolve=lambda reference: resolve_item(store, codec, reference) if store else None,
        item_exists=lambda kind, existing: (
            item_exists(store, main_head, kind, existing)
            if store is not None and main_head is not None
            else False
        ),
        catalogue=catalogue,
        maximum_workflow_depth=codec.definition_limits.maximum_workflow_depth,
        vocabulary=codec.capability_vocabulary,
        module=module,
        model_classes=lambda: (
            model_classes_at(store, main_head, codec)
            if store is not None and main_head is not None
            else {}
        ),
    )
    return definition_problems(content, "content", context, item_id=item_id)


def model_classes_at(
    store: VersionStore, commit: GitObjectId, codec: ItemFileCodec
) -> ClassParents:
    """The classes of the model at the commit, for checking `types` (P-18)."""
    return class_parents(
        triple
        for content in ontology_module_files(store, commit).values()
        for triple in codec.rdf.parse(content).graph.triples
    )
