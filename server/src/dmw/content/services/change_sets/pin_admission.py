"""Every exact pin a write of a project's definitions leaves is one the project may name
(`reference_admission.py`; security review M-3, JD-2; C1-01): none writes a pin unadmitted.
A pin is the project's only while a library version it pins holds it, so each write is judged
against the libraries it leaves pinned:

- a proposal: the definitions of each commit, against the bindings the commit leaves;
- a merge: each definition the change set adds or changes, against the bindings the merge
  leaves, the change set's where it changes them, else the target's, which another merge may
  have moved since the proposal.

A refusal is `DEFINITION_INVALID`, a problem per pin.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.definition_rules import invalid_definitions
from dmw.content.process.graph.item_classes import PROCESS_ITEM_KINDS
from dmw.content.project.bindings_edits import bindings_after
from dmw.content.project.edit_operations import CreateItem, ReplaceItem
from dmw.content.project.item_kinds import item_location_of_path
from dmw.content.project.project_repository import read_item_version
from dmw.content.services.change_sets.change_set_reads import diff_base
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import types_at
from dmw.content.services.process.project_libraries import bindings_closure, read_bindings
from dmw.content.services.process.reference_admission import unadmitted_pins
from dmw.content.versioning.repository_layout import branch_reference
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from pydantic import BaseModel

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.process.bindings import BindingsAt
    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.project.edit_operations import ItemEdit
    from dmw.content.project.item_edits import ItemEditContext
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import LibraryVersion
    from dmw.kernel.ids import CollectionId, ItemId, ProjectId
    from dmw.kernel.refs import GitObjectId

type _Written = list[tuple[str, BaseModel]]
"""Each definition written, under the path its problems name."""


async def require_admitted_edits(
    context: ContentContext,
    collection_id: CollectionId,
    edit_context: ItemEditContext,
    edits: Sequence[ItemEdit],
) -> None:
    """Refuse a commit whose definitions pin what the project may not name, with the
    libraries the commit leaves pinned. An item the commit creates is the project's own: a
    definition can pin it only by the ID its edit gives it."""
    written: _Written = [
        (f"edits.{index}.content", edit.content)
        for index, edit in enumerate(edits)
        if isinstance(edit, CreateItem | ReplaceItem)
    ]
    if not written:
        return
    record = await context.collection(collection_id, CollectionKind.PROJECT_CONTENT)
    bindings = bindings_after(edit_context.stored_bindings, edits).bindings
    libraries = await in_worker_thread(lambda: bindings_closure(context, bindings, collection_id))
    created = frozenset(
        edit.item_id for edit in edits if isinstance(edit, CreateItem) and edit.item_id
    )
    await _require_admitted(
        context, record.project_id, written, libraries, types=edit_context.types, created=created
    )


async def require_admitted_merge(
    context: ContentContext, record: ChangeSetRecord, head: GitObjectId
) -> None:
    """Refuse merging `head` if a definition it adds or changes pins what the project may
    not name with the libraries the merge leaves pinned. Project content only."""
    await context.records.ensure_ready()
    collection = await context.records.collections.find(record.collection_id)
    if collection is None or collection.kind is not CollectionKind.PROJECT_CONTENT:
        return

    def read() -> tuple[_Written, tuple[LibraryVersion, ...]]:
        store = context.open_store(record.collection_id)
        target = branch_reference(record.target_branch_name)
        base = diff_base(store, record, head, target)
        written: _Written = []
        for change in store.changed_files(base, head):
            location = item_location_of_path(change.path)
            if location is None or location.kind not in PROCESS_ITEM_KINDS:
                continue
            if change.new_blob is None:
                continue
            reference = VersionRef(item_id=location.item_id, version=change.new_blob)
            item = read_item_version(store, reference, context.item_files)
            if isinstance(item, ProcessItemVersion):
                written.append((str(reference), item.content))
        left = read_bindings(store, head)
        if _reference(left) == _reference(read_bindings(store, base)):
            target_head = store.read_reference(target)
            left = left if target_head is None else read_bindings(store, target_head)
        bindings = None if left is None else left.bindings
        return written, bindings_closure(context, bindings, record.collection_id)

    written, libraries = await in_worker_thread(read)
    if written:
        at_head = CollectionVersionRef(record.collection_id, head)
        await _require_admitted(
            context,
            collection.project_id,
            written,
            libraries,
            types=lambda: types_at(context, at_head),
        )


async def _require_admitted(  # noqa: PLR0913 - what is written and how it is read
    context: ContentContext,
    project_id: ProjectId,
    written: _Written,
    libraries: Sequence[LibraryVersion],
    *,
    types: Callable[[], TypeModel],
    created: frozenset[ItemId] = frozenset(),
) -> None:
    built = await in_worker_thread(types)
    problems = await unadmitted_pins(
        context, project_id, written, libraries=libraries, types=built, created=created
    )
    if problems:
        raise invalid_definitions(problems)


def _reference(bindings: BindingsAt | None) -> VersionRef | None:
    return None if bindings is None else bindings.reference
