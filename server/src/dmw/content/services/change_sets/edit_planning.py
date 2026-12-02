"""Item edits planned as tree changes on a commit of a project's content (D-11, D-12):
derivations expanded into ordinary edits first (ADR-0037 D7), then a new Workflow under a held
name made that Workflow's next version (`named_versions.py`, workflow-names WN-3), the kinds
they write admitted,
then new pins admitted and checked, no required library unpinned (ADR-0037 D2), every edit
validated against the bindings the commit leaves, no new item may take an ID another
project's content holds (D-3), and every pin a definition writes is one the project may name
(`pin_admission.py`, C1-01)."""

from __future__ import annotations

from functools import cache
from typing import TYPE_CHECKING

from dmw.content.project.bindings_edits import (
    bindings_after,
    bindings_changes,
    pins_dropped,
    pins_written,
)
from dmw.content.project.edit_operations import CarryCopies, DeriveItem, edited_kind
from dmw.content.project.item_derivations import derived_edits
from dmw.content.project.item_edits import ItemEditContext, plan_item_edits
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.maintained_edits import checked_maintained_edits
from dmw.content.project.named_versions import TreeWorkflows, named_edits
from dmw.content.project.project_repository import held_derivations, ontology_module_files
from dmw.content.services.change_sets.pin_admission import require_admitted_edits
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import version_types
from dmw.content.services.process.process_listing import ListedModule, module_workflows
from dmw.content.services.process.project_libraries import (
    bindings_closure,
    library_closure,
    read_bindings,
    searched_modules,
    searched_modules_with,
)
from dmw.content.term_alignment.upstream_modules import require_admissible_pin_edits
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterable, Sequence

    from dmw.content.process.bindings import ProjectBindings
    from dmw.content.process.workflow_offers import ListedWorkflow
    from dmw.content.project.edit_operations import ItemEdit, ProjectEdit
    from dmw.content.project.item_edits import PlannedItemEdits
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import ProjectLibraryService
    from dmw.kernel.ids import CollectionId, ProjectId
    from dmw.kernel.refs import GitObjectId

type PinAdmission = Callable[[frozenset[ProjectId]], Awaitable[None]]
"""Module A's admission of the libraries a commit pins anew or at another version (JD-2):
returns, or raises `PERMISSION_DENIED`. Module B checks no permissions; every writer gives
one, so none writes a pin unadmitted."""


type KindAdmission = Callable[[frozenset[ProjectItemKind]], Awaitable[None]]
"""The caller's admission of the kinds of item a commit writes or removes, asked once
derivations are expanded, so it sees every item a derivation makes: returns, or raises. A
Thread's turn may change only the kinds its step names (mcp-endpoint.md); other writers change
any (`ANY_ITEM_KIND`)."""


async def ANY_ITEM_KIND(kinds: frozenset[ProjectItemKind]) -> None:  # noqa: N802 - a constant
    """The admission of a writer that may change items of every kind."""
    del kinds


async def NO_LIBRARY_PINS(libraries: frozenset[ProjectId]) -> None:  # noqa: N802 - a constant
    """The admission of a writer whose edits never pin a library (annotations, RDF patches,
    questions, saved Workflows): refuses any pin they would write."""
    raise DmwError(
        ErrorCode.PERMISSION_DENIED,
        "This kind of change does not pin libraries; propose the bindings as a change set.",
        details={"libraries": ", ".join(sorted(str(library) for library in libraries))},
    )


async def plan_project_edits(  # noqa: PLR0913 - one plan and its admission
    context: ContentContext,
    libraries: ProjectLibraryService,
    collection_id: CollectionId,
    at_commit: GitObjectId,
    edits: Sequence[ProjectEdit],
    *,
    admit_pins: PinAdmission,
    admit_kinds: KindAdmission = ANY_ITEM_KIND,
    rebuilt: frozenset[ItemId] = frozenset(),
    exact_items: bool = False,
) -> PlannedItemEdits:
    """The edits as tree changes on `at_commit`; raises if any edit is invalid, or
    creates an item whose ID another project holds. A derivation is expanded into the
    ordinary edits it makes before anything is checked, so every rule below sees them; then
    a new Workflow under a name a current one holds becomes its next version (`named_edits`),
    unless the caller keeps every item as declared (`exact_items`: a seed's load replaying
    its recorded history, which its route admits, WN-3f);
    `admit_kinds` is asked about the kinds they write. Pins next: definitions may use them.
    `admit_pins` is asked about the pins the edits write anew compared with `at_commit`,
    the commit they are written on, so a pin kept at its version is not asked again. An edit
    that drops the pin of a required library is `DEFINITION_INVALID`, and so is a definition
    pin the project may not name with the libraries the commit leaves pinned. Only the
    rebuild writes a maintained item: it names those items in `rebuilt`; any other edit of
    one is `MAINTAINED_ITEM_EDITED` (`maintained_edits.py`, ADR-0044)."""

    def expand() -> tuple[ItemEditContext, tuple[ItemEdit, ...]]:
        store = context.open_store(collection_id)
        own = (CollectionVersionRef(collection_id, at_commit), store)
        edit_context = ItemEditContext(
            stored_file_at=lambda path: store.read_file(at_commit, path),
            read_blob=store.read_blob,
            pinned_blob_reader=lambda after: searched_modules_with(context, own, after).read_blob,
            blob_id_of=store.blob_id_of,
            codec=context.item_files,
            catalogue=context.step_catalogue,
            new_item_id=ItemId.generate,
            maximum_edits_per_commit=context.maximum_edits_per_commit,
            types=lambda: version_types(context, own[0], store),
            stored_bindings=read_bindings(store, at_commit),
            ontology_modules=lambda: ontology_module_files(store, at_commit),
            held_derivations=cache(lambda: held_derivations(store, at_commit, context.item_files)),
        )
        expanded = derived_edits(edits, edit_context)
        if exact_items:
            return edit_context, expanded
        pinned = bindings_after(edit_context.stored_bindings, expanded).bindings
        tree = _tree_workflows(context, own[0], pinned)
        return edit_context, named_edits(expanded, tree, origins=_origins(edits, len(expanded)))

    edit_context, item_edits = await in_worker_thread(expand)
    await admit_kinds(frozenset(edited_kind(edit) for edit in item_edits))
    item_edits = checked_maintained_edits(edit_context.stored_bindings, item_edits, rebuilt)
    require_admissible_pin_edits(item_edits)
    if bindings_changes(item_edits):
        stored = await libraries.bindings(CollectionVersionRef(collection_id, at_commit))
        written = pins_written(None if stored is None else stored.bindings, item_edits)
        if written:
            await admit_pins(written)
        dropped = (
            pins_dropped(stored, item_edits) & await context.required_libraries.required_libraries()
        )
        if dropped:
            raise DmwError(
                ErrorCode.DEFINITION_INVALID,
                "Every project keeps the DMW library pinned. Replace a Workflow of it with "
                "one of the project's own instead of unpinning it.",
                details={
                    "rule": "required_library",
                    "libraries": ", ".join(sorted(str(library) for library in dropped)),
                },
            )
    await libraries.require_valid_pins(collection_id, item_edits)

    try:
        plan = await in_worker_thread(lambda: plan_item_edits(item_edits, edit_context))
    except DmwError as error:
        edited = CollectionVersionRef(collection_id, at_commit)
        raise await _held_by_a_pinned_library(context, edited, error) from error
    await _refuse_ids_of_other_collections(context, collection_id, plan.created_item_ids)
    await require_admitted_edits(
        context, collection_id, edit_context, item_edits, plan.created_item_ids
    )
    return plan


def _tree_workflows(
    context: ContentContext, version: CollectionVersionRef, pinned: ProjectBindings | None
) -> TreeWorkflows:
    """The Workflows of the tree at `version` and of the libraries `pinned`, the bindings the
    commit leaves, pin; each read only when the commit writes a Workflow. Synchronous."""

    def listed(modules: Iterable[ListedModule]) -> list[ListedWorkflow]:
        return [named for named, _ in module_workflows(context, modules)]

    def libraries() -> list[ListedWorkflow]:
        """A library that can't be read holds no name here: the definition checks report it at
        each reference that needs it (PG-5), which a name never does."""
        try:
            closure = bindings_closure(context, pinned, version.collection_id)
        except DmwError:
            return []
        found: list[ListedWorkflow] = []
        for library in closure:
            try:
                found.extend(listed((ListedModule(library.version, library.project_id),)))
            except DmwError:
                continue
        return found

    return TreeWorkflows(own=lambda: listed((ListedModule(version, None),)), libraries=libraries)


def _origins(edits: Sequence[ProjectEdit], expanded: int) -> tuple[int, ...]:
    """The caller's edit each expanded edit came from: `derived_edits` keeps each edit in its
    place and puts the ones a derivation or carry moves after them, which come from the
    first of those."""
    moving = next(
        (index for index, edit in enumerate(edits) if isinstance(edit, DeriveItem | CarryCopies)),
        max(len(edits) - 1, 0),
    )
    return (*range(len(edits)), *(moving,) * (expanded - len(edits)))


async def _held_by_a_pinned_library(
    context: ContentContext, edited: CollectionVersionRef, error: DmwError
) -> DmwError:
    """An edit of an item a library this project pins holds, said with that library: a
    project changes a library's item only by deriving it into its own namespace (ADR-0037
    D7, B5). Only an item the pinned library versions hold is named, as a reference made
    here resolves it (PG-5); any other refusal stays as it is."""
    item_id, kind = error.details.get("item_id"), error.details.get("item_kind")
    if (
        error.code is not ErrorCode.RESOURCE_NOT_FOUND
        or not isinstance(item_id, str)
        or not isinstance(kind, str)
    ):
        return error
    item = ItemId.parse(item_id)
    pinned = await in_worker_thread(
        lambda: searched_modules(context, edited).stored_item((ProjectItemKind(kind),), item)
    )
    if pinned is None:
        return error
    owner = await context.records.item_locations.collection_of(item)
    libraries = await in_worker_thread(lambda: library_closure(context, edited))
    holder = next(
        (library.project_id for library in libraries if library.version.collection_id == owner),
        None,
    )
    if holder is None:
        return error
    named = kind.replace("_", " ")
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        f"This {named} belongs to the library {holder}, which this project pins, so this "
        f"project can't replace it. Derive it instead: a `derive` edit names the version "
        "you changed and the Workflow version that runs it, and makes this project's own "
        "copy of it and of each of the library's Workflows on the way (ADR-0037 D7).",
        details={**error.details, "reason": "held_by_library", "owning_project_id": str(holder)},
    )


async def _refuse_ids_of_other_collections(
    context: ContentContext, collection_id: CollectionId, item_ids: Sequence[ItemId]
) -> None:
    """An item ID is unique on a server, so a bare reference finds its content (D-3).
    Creating an item whose ID another project's content holds would make references to
    that ID resolve in the wrong project, so it is refused."""
    for item_id in item_ids:
        owner = await context.records.item_locations.collection_of(item_id)
        if owner is not None and owner != collection_id:
            raise DmwError(
                ErrorCode.RESOURCE_ALREADY_EXISTS,
                f"The item ID {item_id} belongs to another project's content. Item IDs "
                "are unique on a server; create the item with a new ID.",
                details={"resource_kind": "item", "item_id": str(item_id)},
            )
