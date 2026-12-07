"""Which version of each item a seed's change set histories record, in replay order, and last
the one its `items/` layer loads or its retirement leaves (none), so a replay never takes an
item back. A recorded change set the project has no replay of is past when the project holds
its items at its own or later recorded versions, or at a version it made after it held the
change set's base (the version the histories recorded before it): it is left out, and the
report names it. It stops the load for a curator when some of its items are at such newer
versions and others at its base. An item absent before the change set and after it, at a base
equal to a later version, or at a version no record holds (the loader's own, or RDF the server
stores canonical) goes with the rest of the change set.

Versions compare as the server stores them: by their parsed content, so a recorded file an
older server wrote and the upgraded form the server stores of it are one version."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.content.public.project import read_item_file
from dmw.content.public.versioning import canonical_json_bytes
from dmw.kernel.refs import CollectionVersionRef
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.process_seed import git_blob_id

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence

    from dmw.content.public.project import ItemFile
    from dmw.seeding.api_client import DmwApiClient
    from dmw.seeding.change_set_history import ChangeSetHistory
    from dmw.seeding.saved_runs import ReplayedChangeSet, ReplayedItem

Version = str | None
"""An item's version as the server stores it (the digest of its parsed content); `None` where
the item does not exist."""


class Standing(StrEnum):
    """Where a project stands towards a recorded change set it has no replay of."""

    BASE = "base"
    """Some of its items are at the versions it was recorded on, the rest at its own: replay
    it."""
    PAST = "past"
    """Its items are at its own or later recorded versions: it is behind the project."""


@dataclass(frozen=True, slots=True)
class RecordedVersions:
    """Each item's recorded versions, by the position of the change set that recorded them."""

    by_item: Mapping[str, tuple[tuple[int, Version], ...]]
    positions: Mapping[str, int]
    """The recorded change set's ID → its position in replay order."""

    @classmethod
    def of(
        cls,
        histories: Iterable[ChangeSetHistory],
        latest: Iterable[ItemFile] = (),
        retired: Iterable[str] = (),
    ) -> RecordedVersions:
        """`latest`: the item files the seed loads after its histories (its `items/`);
        `retired`: the IDs of the items it removes after them."""
        by_item: dict[str, list[tuple[int, Version]]] = {}
        positions: dict[str, int] = {}
        position = 0
        for history in histories:
            for change_set in history.change_sets:
                positions[change_set.recorded_change_set_id] = position
                for item in _items(change_set):
                    by_item.setdefault(item.item_id, []).append((position, _version(item)))
                position += 1
        for file in latest:
            by_item.setdefault(str(file.item_id), []).append((position, _content_state(file)))
        for item_id in retired:
            by_item.setdefault(item_id, []).append((position, None))
        return cls(
            by_item={item_id: tuple(versions) for item_id, versions in by_item.items()},
            positions=positions,
        )

    def standing(
        self,
        change_set: ReplayedChangeSet,
        current: Mapping[str, Version],
        held: Callable[[str], frozenset[Version]],
    ) -> Standing:
        """Where a project whose items are at `current` stands towards `change_set`: past
        it when an item is at a newer version, a later recorded one or one the project made
        after it held the change set's base. `held(item)`: every version the project's main
        line ever held of an item, read only for an item at a version no history records.
        `SeedingFailedError`, naming the items, when some items are newer and others at the
        base: replaying it would replace the newer, leaving it out would skip the rest."""
        position = self.positions[change_set.recorded_change_set_id]
        replaced: list[str] = []
        ahead: list[str] = []
        either: list[str] = []
        for item in _items(change_set):
            versions = self.by_item[item.item_id]
            base = next((v for p, v in reversed(versions) if p < position), None)
            now = current[item.item_id]
            later = now in {v for p, v in versions if p > position}
            if now in {v for p, v in versions if p == position}:
                continue
            if now == base and later:  # absent before it and after, or an upgraded file
                either.append(item.item_id)
            elif now == base:
                replaced.append(item.item_id)
            elif later or (base is not None and base in held(item.item_id)):
                ahead.append(item.item_id)
            else:  # no record holds it: the loader's own, or RDF the server made canonical
                either.append(item.item_id)
        if ahead and replaced:
            message = (
                f"The replay of {change_set.recorded_change_set_id} would replace newer versions "
                f"of {', '.join(sorted(ahead))} beside {', '.join(sorted(replaced))} at the "
                "versions it was recorded on; nothing of it was written. A curator decides in "
                "Reviews."
            )
            raise SeedingFailedError(message)
        if ahead or not (replaced or either):
            return Standing.PAST
        return Standing.BASE

    def current(
        self, api: DmwApiClient, project_id: str, change_set: ReplayedChangeSet
    ) -> dict[str, Version]:
        """The project's version of each item `change_set` records."""
        return {
            item.item_id: _stored(api, api.item_reference(project_id, item.item_id))
            for item in _items(change_set)
        }


def held_versions(api: DmwApiClient, project_id: str) -> Callable[[str], frozenset[Version]]:
    """Every version the project's main line ever held of an item (its usage's versions,
    read from the content repository's history, not from a bounded list of merges)."""

    def held(item_id: str) -> frozenset[Version]:
        latest = CollectionVersionRef.parse(api.project_content(project_id).latest_version)
        return frozenset(
            _stored(api, origin.reference)
            for origin in api.item_origins(project_id, item_id, str(latest.commit))
        )

    return held


def held_revisions(
    api: DmwApiClient, project_id: str, head: str, revisions: Sequence[tuple[ReplayedItem, ...]]
) -> int:
    """How many of a change set's `revisions`, from the first, its `head` holds: the most
    after which every item they write is at the version the latest of them records."""
    at_head = {entry.item_id: entry.reference for entry in api.items(project_id, head)}
    written = {item.item_id for items in revisions for item in items}
    stored = {item_id: _stored(api, at_head.get(item_id)) for item_id in written}
    recorded: dict[str, Version] = {}
    held = 0
    for number, items in enumerate(revisions, start=1):
        recorded.update((item.item_id, _version(item)) for item in items)
        if all(stored[item_id] == version for item_id, version in recorded.items()):
            held = number
    return held


def _items(change_set: ReplayedChangeSet) -> tuple[ReplayedItem, ...]:
    return (*change_set.items, *(i for r in change_set.revisions for i in r.items))


def _version(item: ReplayedItem) -> Version:
    return None if item.file is None else _state(item.file.encode())


def _stored(api: DmwApiClient, reference: str | None) -> Version:
    return None if reference is None else _state(api.item_file(reference))


def _state(file: bytes) -> str:
    return _content_state(read_item_file(file))


def _content_state(file: ItemFile) -> str:
    return git_blob_id(canonical_json_bytes(file.content.model_dump(mode="json")))
