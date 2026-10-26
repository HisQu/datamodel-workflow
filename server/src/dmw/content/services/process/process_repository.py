"""Synchronous reads of process items in a project content repository and the library
versions it pins, for the process item service's worker threads (processes.md P-5, P-12,
P-13)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter, ValidationError

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.bindings import module_of, project_bindings_of
from dmw.content.process.definition_files import PROCESS_CONTENT_TYPES
from dmw.content.process.definition_rules import (
    DefinitionContext,
    DefinitionProblem,
    definition_problems,
    resolve_pinned,
)
from dmw.content.process.vocabulary_types import class_parents
from dmw.content.project.bindings_edits import (
    SECOND_BINDINGS,
    BindingsChange,
    bindings_after,
)
from dmw.content.project.item_contents import ItemContent
from dmw.content.project.item_kinds import item_paths
from dmw.content.project.project_repository import ontology_module_files
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import JsonValue

    from dmw.content.process.bindings import BindingsAt, ProjectBindings
    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.process.vocabulary_types import ClassParents
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.services.process.project_libraries import SearchedModules
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId, VersionRef

MAXIMUM_REVIEWED_HISTORY: Final = 100_000
"""Commits of `main` searched for a version; beyond it a version counts as not reviewed."""
_ITEM_CONTENT_ADAPTER: Final = TypeAdapter[ItemContent](ItemContent)


def _own_item_exists(modules: SearchedModules, kind: ProjectItemKind, item_id: ItemId) -> bool:
    version, store = modules.own
    return any(
        store.read_file(version.commit, path) is not None for path in item_paths(kind, item_id)
    )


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
    stored_bindings: BindingsAt | None,
    modules_for: Callable[[ProjectBindings | None], SearchedModules] | None,
    codec: ItemFileCodec,
    catalogue: StepCatalogue,
    item_id: ItemId,
) -> list[DefinitionProblem]:
    """Every problem saving `raw_content` as item `item_id` on top of the version with the
    `stored_bindings` would report: its shape, its size limits and the cross-item rules
    (W-12, P-12). References resolve as at a run, in the project and then in the libraries
    the bindings the save leaves pin (PG-5, `modules_for` those bindings); with no
    repository yet, every one is missing. Writes nothing."""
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
    changes = (
        (BindingsChange(0, item_id, project_bindings_of(content)),)
        if isinstance(content, ArtifactContent)
        else ()
    )
    after = bindings_after(stored_bindings, changes)
    if after.second:
        return [DefinitionProblem("content", SECOND_BINDINGS)]
    if not isinstance(content, PROCESS_CONTENT_TYPES):
        return []
    modules = modules_for(after.bindings) if modules_for is not None else None
    context = DefinitionContext(
        resolve=lambda reference: (
            resolve_pinned(modules.read_blob, codec, reference) if modules else None
        ),
        # The project's own tree only: a role binds one of the project's own items (PG-5).
        item_exists=lambda kind, existing: (
            modules is not None and _own_item_exists(modules, kind, existing)
        ),
        catalogue=catalogue,
        maximum_workflow_depth=codec.definition_limits.maximum_workflow_depth,
        vocabulary=codec.capability_vocabulary,
        module=module_of(after.bindings),
        model_classes=lambda: _own_model_classes(modules, codec) if modules else {},
    )
    return definition_problems(content, "content", context, item_id=item_id)


def _own_model_classes(modules: SearchedModules, codec: ItemFileCodec) -> ClassParents:
    """`types` name classes of the project's own model, not of a library (P-18)."""
    version, store = modules.own
    return model_classes_at(store, version.commit, codec)


def model_classes_at(
    store: VersionStore, commit: GitObjectId, codec: ItemFileCodec
) -> ClassParents:
    """The classes of the model at the commit, for checking `types` (P-18)."""
    return class_parents(
        triple
        for content in ontology_module_files(store, commit).values()
        for triple in codec.rdf.parse(content).graph.triples
    )
