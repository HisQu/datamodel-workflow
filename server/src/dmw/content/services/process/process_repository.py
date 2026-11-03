"""Synchronous reads of process items in a project content repository and the library
versions it pins, for the process item service's worker threads (processes.md P-5, P-12,
P-13)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter, ValidationError

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.bindings import module_of
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.definition_files import PROCESS_CONTENT_TYPES, parse_definition
from dmw.content.process.definition_rules import (
    DefinitionContext,
    DefinitionProblem,
    definition_problems,
    resolve_pinned,
)
from dmw.content.process.vocabulary_types import class_parents
from dmw.content.project.bindings_edits import (
    SECOND_BINDINGS,
    bindings_after,
)
from dmw.content.project.edit_operations import CreateItem
from dmw.content.project.item_contents import ItemContent
from dmw.content.project.item_kinds import item_paths
from dmw.content.project.project_repository import ontology_module_files
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import JsonValue
    from pydantic_core import ErrorDetails

    from dmw.content.process.bindings import BindingsAt, ProjectBindings
    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.process.definition_context import TypeModelReader
    from dmw.content.process.vocabulary_types import ClassParents
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.services.process.project_libraries import SearchedModules
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId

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
    types: TypeModelReader = core_types,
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
            _field_problem(problem)
            for problem in error.errors(include_url=False, include_input=False)
        ]
    try:
        codec.serialise(item_id, content)
    except DmwError as error:
        return [DefinitionProblem("content", error.message)]
    after = bindings_after(stored_bindings, [CreateItem(content, item_id=item_id)])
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
        types=types,
    )
    return definition_problems(content, "content", context, item_id=item_id)


_LENGTH_BOUNDS: Final = ("min_length", "max_length")


def _field_problem(problem: ErrorDetails) -> DefinitionProblem:
    """A field check that failed, by the check's name and a length bound, so the web says it
    in the reader's language (TB2-02). A validator's own rule keeps its sentence, without
    pydantic's prefix, and names no check."""
    path = ".".join(["content", *(str(part) for part in problem["loc"])])
    context = problem.get("ctx", {})
    if problem["type"] == "value_error":
        return DefinitionProblem(path, str(context.get("error", problem["msg"])))
    bound = next((context[name] for name in _LENGTH_BOUNDS if name in context), None)
    return DefinitionProblem(
        path, problem["msg"], check=problem["type"], limit=bound if isinstance(bound, int) else None
    )


def draft_version(
    raw_content: JsonValue,
    *,
    item_id: ItemId,
    codec: ItemFileCodec,
    blob_id_of: Callable[[bytes], GitObjectId],
) -> ProcessItemVersion | None:
    """The process item version a draft would be saved as, read back as the process graph
    reads a stored file; `None` for an item of another kind. Only for a draft that
    `validation_problems` found nothing in."""
    content = _ITEM_CONTENT_ADAPTER.validate_python(raw_content)
    if not isinstance(content, PROCESS_CONTENT_TYPES):
        return None
    stored = codec.serialise(item_id, content)
    return ProcessItemVersion(
        reference=VersionRef(item_id=item_id, version=blob_id_of(stored)),
        content=parse_definition(stored).content,
    )


def _own_model_classes(modules: SearchedModules, codec: ItemFileCodec) -> ClassParents:
    """The classes of the project's own model at its version, for `types` (P-18): types
    name the project's classes, not a library's."""
    version, store = modules.own
    return class_parents(
        triple
        for content in ontology_module_files(store, version.commit).values()
        for triple in codec.rdf.parse(content).graph.triples
    )
