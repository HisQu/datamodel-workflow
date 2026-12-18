"""Move dependents (#282): the items of a change set's head that pin another version of an item
the change set changes, moved to the version it gives that item, with every item that pins one
of theirs (`pin_moves.moved_dependents`). The review page lists them and a reviewer moves them
into the same change set with one action, committed as any edit is; nothing moves unasked.
Built provisionally, awaiting acceptance: offered, never applied by default, and no pin is
marked to keep (#282's open questions). Synchronous, for a worker thread."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.project.edit_operations import ReplaceItem
from dmw.content.project.item_files import display_name, read_item_file
from dmw.content.project.pin_moves import HeldVersion, moved_dependents
from dmw.content.project.project_repository import list_item_files
from dmw.content.services.change_sets.change_set_heads import touched_items
from dmw.content.services.process.model_closure import version_types
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.services.change_sets.change_set_heads import ComparedVersions
    from dmw.content.services.context import ContentContext
    from dmw.kernel.refs import GitObjectId


@dataclass(frozen=True, slots=True)
class DependentMove:
    """One item the move gives a new version: its version at the head, and the next."""

    kind: ProjectItemKind
    name: str
    moved_from: VersionRef
    moved_to: VersionRef


@dataclass(frozen=True, slots=True)
class DependentMoves:
    """What moving dependents would do on the change set's `head`: the moves to show, and the
    edits that make them."""

    head: GitObjectId
    moves: tuple[DependentMove, ...]
    edits: tuple[ReplaceItem, ...]


def dependent_moves_at(context: ContentContext, compared: ComparedVersions) -> DependentMoves:
    """The moves on `compared.head`, for the items it changes from `compared.base`."""
    store = context.open_store(compared.collection_id)
    held = {entry.location.item_id: entry for entry in list_item_files(store, compared.head)}
    changed = {
        location.item_id: held[location.item_id].file.blob
        for location in touched_items(store, compared.base, compared.head)
        if location.item_id in held
    }
    # An RDF item pins no version, so its (large) file is never read here.
    stored = {
        item_id: (entry, _required(store.read_blob(entry.file.blob)))
        for item_id, entry in held.items()
        if not entry.location.kind.is_rdf_graph
    }
    items = {
        item_id: HeldVersion(entry.file.blob, read_item_file(content).content)
        for item_id, (entry, content) in stored.items()
    }
    head = CollectionVersionRef(compared.collection_id, compared.head)
    moved = moved_dependents(
        items,
        changed,
        lambda item_id, content: store.blob_id_of(context.item_files.serialise(item_id, content)),
        types=version_types(context, head, store),
    )
    ordered = sorted(moved.items(), key=lambda pair: str(pair[0]))
    return DependentMoves(
        head=compared.head,
        moves=tuple(
            DependentMove(
                kind=stored[item_id][0].location.kind,
                name=display_name(stored[item_id][0].location.kind, stored[item_id][1], None),
                moved_from=VersionRef(item_id, items[item_id].blob),
                moved_to=VersionRef(item_id, version.blob),
            )
            for item_id, version in ordered
        ),
        edits=tuple(
            ReplaceItem(item_id=item_id, content=version.content, based_on=items[item_id].blob)
            for item_id, version in ordered
        ),
    )


def _required(content: bytes | None) -> bytes:
    if content is None:
        message = "An item's blob is missing from the store."
        raise DmwError(ErrorCode.STORED_CONTENT_INVALID, message)
    return content
