"""Move dependents (#282): the items of a change set's head that pin another version of an item
the change set changes, moved to the version it gives that item, with every item that pins one
of theirs (`pin_moves.moved_dependents`). The review page lists them and a reviewer moves them
into the same change set with one action, committed as any edit is; nothing moves unasked.
Built provisionally, awaiting acceptance: offered, never applied by default, and no pin is
marked to keep (#282's open questions). And taking over the versions around one item at a
model version (`pin_moves.taken_over`), which an item's page offers and the "Take over new
versions" Run proposes (19 Dec). Synchronous, for a worker thread."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Self

from dmw.content.project.edit_operations import ReplaceItem
from dmw.content.project.item_files import display_name, read_item_file
from dmw.content.project.pin_moves import HeldVersion, moved_dependents, taken_over
from dmw.content.project.project_repository import list_item_files
from dmw.content.services.change_sets.change_set_heads import touched_items
from dmw.content.services.process.model_closure import version_types
from dmw.content.services.project.upstream_pins import pinned_repositories
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.project.pin_moves import MovedVersion
    from dmw.content.project.project_repository import StoredItemFile
    from dmw.content.services.change_sets.change_set_heads import ComparedVersions
    from dmw.content.services.context import ContentContext
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ItemId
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


@dataclass(frozen=True, slots=True)
class TakenOver:
    """What taking over the versions around one item does: its name, the moves, and the
    repository its file is pinned to, whose import takes the item's newer versions over."""

    name: str
    moves: DependentMoves
    upstream: str | None


def dependent_moves_at(context: ContentContext, compared: ComparedVersions) -> DependentMoves:
    """The moves on `compared.head`, for the items it changes from `compared.base`."""
    held = _HeldItems.at(context, CollectionVersionRef(compared.collection_id, compared.head))
    changed = {
        location.item_id: held.items[location.item_id].blob
        for location in touched_items(held.store, compared.base, compared.head)
        if location.item_id in held.items
    }
    return held.moves(moved_dependents(held.items, changed, held.fingerprint, types=held.types))


def taken_over_at(
    context: ContentContext, version: CollectionVersionRef, item_id: ItemId
) -> TakenOver:
    """What taking over the versions around `item_id` does at `version` (`taken_over`): its
    own pins to older versions of the items there, and every pin to an older version of it;
    and the repository the upstream pins follow for its file, if they name it.
    `RESOURCE_NOT_FOUND` if the version holds no such item."""
    held = _HeldItems.at(context, version, also=item_id)
    if item_id not in held.items:
        message = "This model version holds no item with this ID."
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, message, details={"item_id": str(item_id)})
    entry, content = held.entries[item_id]
    return TakenOver(
        name=display_name(entry.location.kind, content, None),
        moves=held.moves(taken_over(held.items, item_id, held.fingerprint, types=held.types)),
        upstream=pinned_repositories(context, version).get(str(item_id)),
    )


@dataclass(frozen=True, slots=True)
class _HeldItems:
    """The items a version holds, as the cascade starts from them."""

    context: ContentContext
    store: VersionStore
    head: GitObjectId
    entries: Mapping[ItemId, tuple[StoredItemFile, bytes]]
    items: Mapping[ItemId, HeldVersion]
    types: TypeModel

    @classmethod
    def at(
        cls, context: ContentContext, version: CollectionVersionRef, also: ItemId | None = None
    ) -> Self:
        """An RDF item pins no version, so its (large) file is read only when it is `also`."""
        store = context.open_store(version.collection_id)
        entries = {
            entry.location.item_id: (entry, _required(store.read_blob(entry.file.blob)))
            for entry in list_item_files(store, version.commit)
            if not entry.location.kind.is_rdf_graph or entry.location.item_id == also
        }
        items = {
            item_id: HeldVersion(entry.file.blob, read_item_file(content).content)
            for item_id, (entry, content) in entries.items()
        }
        return cls(
            context, store, version.commit, entries, items, version_types(context, version, store)
        )

    def fingerprint(self, item_id: ItemId, content: AnyItemContent) -> GitObjectId:
        return self.store.blob_id_of(self.context.item_files.serialise(item_id, content))

    def moves(self, moved: Mapping[ItemId, MovedVersion]) -> DependentMoves:
        ordered = sorted(moved.items(), key=lambda pair: str(pair[0]))
        return DependentMoves(
            head=self.head,
            moves=tuple(
                DependentMove(
                    kind=self.entries[item_id][0].location.kind,
                    name=display_name(
                        self.entries[item_id][0].location.kind, self.entries[item_id][1], None
                    ),
                    moved_from=VersionRef(item_id, self.items[item_id].blob),
                    moved_to=VersionRef(item_id, version.blob),
                )
                for item_id, version in ordered
            ),
            edits=tuple(
                ReplaceItem(
                    item_id=item_id, content=version.content, based_on=self.items[item_id].blob
                )
                for item_id, version in ordered
            ),
        )


def _required(content: bytes | None) -> bytes:
    if content is None:
        message = "An item's blob is missing from the store."
        raise DmwError(ErrorCode.STORED_CONTENT_INVALID, message)
    return content
