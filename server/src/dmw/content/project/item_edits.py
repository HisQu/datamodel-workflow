"""Turn a change set's item edits into tree changes (D-8 to D-10, W-12). Pure but for CPU
work and the reads it is given.

Every edit is serialised to its canonical file. An edit whose file equals the stored one
changes nothing, so re-sending an unchanged item (however it is formatted) makes no
commit. Replacing, patching or removing needs the item to exist in the tree the edits
apply to, and at the version the edit was `based_on` if it names one. One commit edits
each item at most once. Definitions written by the commit are checked across items last,
so a step may pin a prompt the same commit writes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cache
from typing import TYPE_CHECKING

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.bindings import (
    BINDINGS_SCHEMA,
    BindingsAt,
    ProjectBindings,
    module_of,
    project_bindings_of,
)
from dmw.content.process.definition_files import (
    PROCESS_CONTENT_TYPES,
    is_definition_file,
    parse_definition,
)
from dmw.content.process.definition_rules import (
    DefinitionContext,
    DefinitionProblem,
    EditedDefinition,
    invalid_definitions,
    require_valid_definitions,
    resolve_pinned,
)
from dmw.content.process.tools import ToolContent
from dmw.content.process.vocabulary_types import class_parents
from dmw.content.project.edit_operations import (
    CreateItem,
    PatchRdfItem,
    RemoveItem,
    ReplaceItem,
)
from dmw.content.project.item_contents import OntologyModuleContent
from dmw.content.project.item_kinds import ProjectItemKind, item_path, item_paths
from dmw.content.project.rdf_patches import patched_rdf_content
from dmw.content.versioning.ports import RemoveFile, WriteFile
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.process.definition_context import BlobReader
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.vocabulary_types import ClassParents
    from dmw.content.project.edit_operations import ItemEdit
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.versioning.ports import RepositoryPath, StoredFile, TreeChange
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId


@dataclass(frozen=True, slots=True)
class PlannedItemEdits:
    changes: tuple[TreeChange, ...]
    created_item_ids: tuple[ItemId, ...]
    message: str
    """The commit message: what the edits do, by count."""


def no_ontology_modules() -> Mapping[ItemId, bytes]:
    """Where no model is read: no ontology module, so every type is unknown."""
    return {}


@dataclass(frozen=True, slots=True)
class ItemEditContext:
    """What planning reads: the files the edits apply to, blobs, the codec, the catalogue."""

    stored_file_at: Callable[[RepositoryPath], StoredFile | None]
    read_blob: Callable[[GitObjectId], bytes | None]
    pinned_blob_reader: Callable[[ProjectBindings | None], BlobReader]
    """For the bindings the project has once the edits apply, a reader of the blobs pinned
    references name where a run finds them: the repository, then those libraries (PG-5)."""
    blob_id_of: Callable[[bytes], GitObjectId]
    codec: ItemFileCodec
    catalogue: StepCatalogue
    new_item_id: Callable[[], ItemId]
    maximum_edits_per_commit: int
    stored_bindings: BindingsAt | None = None
    """The bindings artifact in the tree the edits apply to (PG-5)."""
    ontology_modules: Callable[[], Mapping[ItemId, bytes]] = no_ontology_modules
    """The ontology module files the edits apply to, by item, read only when a definition
    has `types` (P-18)."""


@dataclass(slots=True)
class _Plan:
    changes: list[TreeChange]
    created: list[ItemId]
    edited: set[ItemId]
    written: dict[GitObjectId, bytes]
    definitions: list[EditedDefinition]
    modules: dict[ItemId, bytes | None] = field(default_factory=dict)
    """Ontology modules this commit writes, or removes (`None`)."""
    bindings: dict[ItemId, _BindingsItem] = field(default_factory=dict)
    """The bindings artifacts of the tree once the edits apply, by item: the stored one,
    overlaid with those this commit writes, rewrites as another artifact or removes."""
    replaced: int = 0
    removed: int = 0


def plan_item_edits(edits: Sequence[ItemEdit], context: ItemEditContext) -> PlannedItemEdits:
    if len(edits) > context.maximum_edits_per_commit:
        raise DmwError(
            ErrorCode.CONTENT_LIMIT_EXCEEDED,
            f"One commit may edit at most {context.maximum_edits_per_commit} items.",
            details={"setting": "content.maximum_edits_per_commit"},
        )
    plan = _Plan(changes=[], created=[], edited=set(), written={}, definitions=[])
    if (base := context.stored_bindings) is not None:
        plan.bindings[base.reference.item_id] = _BindingsItem(None, base.bindings)
    for index, edit in enumerate(edits):
        match edit:
            case CreateItem(content=content, item_id=given_item_id):
                item_id = given_item_id if given_item_id is not None else context.new_item_id()
                _require_new(context, plan, content.item_kind, item_id)
                plan.created.append(item_id)
                _write(
                    plan,
                    context,
                    edit_index=index,
                    path=item_path(content.item_kind, item_id, _suffix_of(content)),
                    item_id=item_id,
                    content=content,
                    stored_blob=None,
                )
            case ReplaceItem(item_id=item_id, content=content, based_on=based_on):
                stored = _existing(context, plan, content.item_kind, item_id, based_on)
                path = item_path(content.item_kind, item_id, _suffix_of(content))
                if path != stored.path:
                    plan.changes.append(RemoveFile(stored.path))
                if _write(
                    plan,
                    context,
                    edit_index=index,
                    path=path,
                    item_id=item_id,
                    content=content,
                    stored_blob=stored.blob,
                ):
                    plan.replaced += 1
            case PatchRdfItem(kind=kind, item_id=item_id, based_on=based_on):
                if not kind.is_rdf_graph:
                    raise DmwError(
                        ErrorCode.INVALID_VALUE,
                        "Only ontology modules and shapes graphs take triple patches.",
                        details={"field": "kind", "item_kind": kind.value},
                    )
                stored = _existing(context, plan, kind, item_id, based_on)
                content = patched_rdf_content(
                    _required(context, stored.blob), edit, context.codec.rdf
                )
                if _write(
                    plan,
                    context,
                    edit_index=index,
                    path=stored.path,
                    item_id=item_id,
                    content=content,
                    stored_blob=stored.blob,
                ):
                    plan.replaced += 1
            case RemoveItem(kind=kind, item_id=item_id, based_on=based_on):
                stored = _existing(context, plan, kind, item_id, based_on)
                plan.changes.append(RemoveFile(stored.path))
                plan.removed += 1
                if kind is ProjectItemKind.ONTOLOGY_MODULE:
                    plan.modules[item_id] = None
                plan.bindings.pop(item_id, None)
    bindings = _final_bindings(plan)
    read_pinned_blob = context.pinned_blob_reader(bindings)
    require_valid_definitions(
        plan.definitions,
        DefinitionContext(
            resolve=lambda reference: resolve_pinned(
                lambda blob: plan.written.get(blob) or read_pinned_blob(blob),
                context.codec,
                reference,
            ),
            item_exists=lambda kind, item_id: _item_exists(context, plan, kind, item_id),
            catalogue=context.catalogue,
            maximum_workflow_depth=context.codec.definition_limits.maximum_workflow_depth,
            vocabulary=context.codec.capability_vocabulary,
            module=module_of(bindings),
            model_classes=cache(lambda: _model_classes(context, plan)),
        ),
    )
    return PlannedItemEdits(
        changes=tuple(plan.changes),
        created_item_ids=tuple(plan.created),
        message=(
            f"Edit project content: {len(plan.created)} created, {plan.replaced} replaced, "
            f"{plan.removed} removed"
        ),
    )


def _write(  # noqa: PLR0913 - the plan, then what one edit writes where
    plan: _Plan,
    context: ItemEditContext,
    *,
    edit_index: int,
    path: RepositoryPath,
    item_id: ItemId,
    content: AnyItemContent,
    stored_blob: GitObjectId | None,
) -> bool:
    """Plan writing `content`; False if it equals the stored file."""
    file_content = context.codec.serialise(item_id, content)
    blob = context.blob_id_of(file_content)
    if isinstance(content, OntologyModuleContent):
        plan.modules[item_id] = file_content
    if isinstance(content, ArtifactContent):
        written = project_bindings_of(content)
        if written is None:
            plan.bindings.pop(item_id, None)
        else:
            plan.bindings[item_id] = _BindingsItem(edit_index, written)
    if isinstance(content, PROCESS_CONTENT_TYPES):
        definition: ProcessContent = content
        plan.definitions.append(
            EditedDefinition(
                edit_index=edit_index,
                item_id=item_id,
                content=definition,
                previous=_stored_definition(context, stored_blob),
            )
        )
    if blob == stored_blob:
        return False
    plan.written[blob] = file_content
    plan.changes.append(WriteFile(path, file_content))
    return True


def _stored_definition(
    context: ItemEditContext, stored_blob: GitObjectId | None
) -> ProcessContent | None:
    """The definition an edit replaces, if it is one."""
    if stored_blob is None:
        return None
    stored = context.read_blob(stored_blob)
    if stored is None or not is_definition_file(stored):
        return None
    return parse_definition(stored).content


def _require_new(
    context: ItemEditContext, plan: _Plan, kind: ProjectItemKind, item_id: ItemId
) -> None:
    if item_id in plan.edited or _stored_item_file(context, kind, item_id) is not None:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A created item needs a new item ID.",
            details={"item_id": str(item_id)},
        )
    plan.edited.add(item_id)


def _existing(
    context: ItemEditContext,
    plan: _Plan,
    kind: ProjectItemKind,
    item_id: ItemId,
    based_on: GitObjectId | None,
) -> StoredFile:
    if item_id in plan.edited:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "One commit may edit each item only once.",
            details={"item_id": str(item_id)},
        )
    plan.edited.add(item_id)
    stored = _stored_item_file(context, kind, item_id)
    if stored is None:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            f"The change set has no {kind.value.replace('_', ' ')} with this ID.",
            details={"resource_kind": "item", "item_kind": kind.value, "item_id": str(item_id)},
        )
    if based_on is not None and based_on != stored.blob:
        raise DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            "The item has another version than the one the edit is based on; read it again.",
            details={
                "item_id": str(item_id),
                "based_on": str(based_on),
                "current_version": str(VersionRef(item_id=item_id, version=stored.blob)),
            },
        )
    return stored


def _stored_item_file(
    context: ItemEditContext, kind: ProjectItemKind, item_id: ItemId
) -> StoredFile | None:
    return next(
        (
            stored
            for path in item_paths(kind, item_id)
            if (stored := context.stored_file_at(path)) is not None
        ),
        None,
    )


def _item_exists(
    context: ItemEditContext, plan: _Plan, kind: ProjectItemKind, item_id: ItemId
) -> bool:
    """In the tree the edits apply to, or written by this commit."""
    return _stored_item_file(context, kind, item_id) is not None or any(
        edited.item_id == item_id and edited.content.item_kind is kind
        for edited in plan.definitions
    )


def _model_classes(context: ItemEditContext, plan: _Plan) -> ClassParents:
    """The classes of the model after the edits: the stored modules, overlaid with the ones
    this commit writes or removes."""
    files = {**context.ontology_modules(), **plan.modules}
    return class_parents(
        triple
        for content in files.values()
        if content is not None
        for triple in context.codec.rdf.parse(content).graph.triples
    )


def _suffix_of(content: AnyItemContent) -> str | None:
    """The file suffix a content needs where its kind has several (artifacts, tools)."""
    return content.file_suffix if isinstance(content, ArtifactContent | ToolContent) else None


def _required(context: ItemEditContext, blob: GitObjectId) -> bytes:
    content = context.read_blob(blob)
    if content is None:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            "A tree names a blob the repository does not have.",
            details={"blob": str(blob)},
        )
    return content


@dataclass(frozen=True, slots=True)
class _BindingsItem:
    edit_index: int | None
    """The edit that writes it; `None` for the stored one."""
    bindings: ProjectBindings


def _final_bindings(plan: _Plan) -> ProjectBindings | None:
    """The project's bindings once the edits apply; `DEFINITION_INVALID` if the tree would
    hold more than one bindings artifact."""
    if len(plan.bindings) <= 1:
        return next((item.bindings for item in plan.bindings.values()), None)
    raise invalid_definitions(
        [
            DefinitionProblem(
                f"edits.{item.edit_index}.content",
                f"A project has at most one {BINDINGS_SCHEMA} artifact; remove or replace the "
                "other one in the same commit.",
            )
            for item in plan.bindings.values()
            if item.edit_index is not None
        ]
    )
