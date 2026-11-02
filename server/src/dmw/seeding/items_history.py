"""Recording a seed's `items/` in its history (`dmw-seed-history`), so a fresh install builds
every definition version a release of the seed shipped (PG-5).

A seed's history (change_set_history.py) replays before its `items/` layer. A definition
version leaves `items/` with the next edit, and from then on only the history builds it. So the
history builds every definition version `items/` holds (the library's
tests/seed/test_library_seed.py checks it, from the files alone). Recording writes the versions
`items/` holds that the history does not build as one change set in a new history file after the
others, so a server that replayed the earlier files replays only the new one. The change set is
titled as the loader's own `items/` change set, which is what it records ahead of time.

`dmw-seed-history --from-git REV` records the states `items/` had at REV and at each later
first-parent commit that changed it, oldest first, in one file. Consecutive states whose new
versions are of different items share one change set, which then holds every version of each.

Definitions only: they are stored as written, so their version is their file's Git blob and a
pin names it. RDF items and questions are stored in canonical form and compared by content; the
`items/` layer brings them as before.

An item the seed retires (`seed.json` `retired`) is recorded only where the history created it.
An installation may have run its later versions, as live ran Extraction mode until the library
retired it. A replay doesn't bring back a retired item the project no longer holds
(saved_run_seeding.py): a removed item comes back only as draft or active. So one the history
never created would never be replayed. The library's only such item, "Render the regests" of
27 Oct, is refused by today's checks anyway: it reads an input that today's catalogue renders
as another kind.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.public.project import read_item_file
from dmw.kernel.errors import DmwError
from dmw.seeding.change_set_history import (
    CHANGE_SET_HISTORY_FORMAT,
    HISTORY_SUFFIX,
    ChangeSetHistory,
    HistorySource,
    history_bytes,
)
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.loader_change_sets import change_set_title
from dmw.seeding.process_seed import ITEMS_DIRECTORY, git_blob_id, read_seed_manifest
from dmw.seeding.saved_runs import ReplayedChangeSet, ReplayedItem

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from dmw.content.public.project import ProjectItemKind
    from dmw.seeding.process_seed import ProcessSeed

_RECORDED_IDS: Final = uuid.UUID("01a1a1c0-6d2b-7c3e-9f00-5eed1e15707e")
"""The namespace of a recorded change set's ID, derived from the versions it holds, so
recording one state twice gives one ID, and its replay one title."""
_LABELS_SHOWN: Final = 5


@dataclass(frozen=True, slots=True)
class DefinitionFile:
    """A definition's exact file, as one state of `items/` held it."""

    item_id: str
    kind: ProjectItemKind
    content: bytes

    @property
    def version(self) -> str:
        return git_blob_id(self.content)


@dataclass(frozen=True, slots=True)
class ItemsState:
    """The definitions `items/` held at one point."""

    label: str
    """Where the state comes from, for the merge reason: a commit, or the seed folder."""
    definitions: tuple[DefinitionFile, ...]


@dataclass(slots=True)
class _Group:
    labels: list[str]
    definitions: dict[str, DefinitionFile] = field(default_factory=dict)


def definitions_in(files: Iterable[tuple[str, bytes]]) -> tuple[DefinitionFile, ...]:
    """The definitions among item files, each given with the path it is shown by;
    `SeedingFailedError` naming a file that is no item file."""
    found: list[DefinitionFile] = []
    for shown_as, content in files:
        try:
            item = read_item_file(content)
        except DmwError as error:
            message = f"{shown_as} is no item file: {error.message}"
            raise SeedingFailedError(message) from error
        kind = item.content.item_kind
        if kind.is_process_definition:
            found.append(DefinitionFile(str(item.item_id), kind, content))
    return tuple(found)


def seed_folder_state(seed: ProcessSeed) -> ItemsState:
    """The definitions the seed's item folders hold now."""
    return ItemsState(
        label="the seed folder",
        definitions=tuple(
            DefinitionFile(str(item.file.item_id), item.kind, item.content)
            for item in seed.items
            if item.stored_as_written
        ),
    )


def built_versions(histories: Iterable[ChangeSetHistory]) -> set[tuple[str, str]]:
    """(item ID, version) of every definition file the histories record, in any revision."""
    return {
        (item.item_id, git_blob_id(item.file.encode()))
        for history in histories
        for change_set in history.change_sets
        for items in (change_set.items, *(revision.items for revision in change_set.revisions))
        for item in items
        if item.file is not None
    }


def recorded_change_sets(
    seed: ProcessSeed, states: Sequence[ItemsState]
) -> tuple[ReplayedChangeSet, ...]:
    """The change sets that build every definition version `states` hold, oldest first, that
    the seed's history does not build, but of a retired item the history never created; none
    if it builds them all."""
    built = built_versions(seed.history)
    known = {item_id for item_id, _version in built}
    never_replayed = {item.item_id for item in seed.retired} - known
    groups: list[_Group] = []
    for state in states:
        new = {
            definition.item_id: definition
            for definition in state.definitions
            if (definition.item_id, definition.version) not in built
            and definition.item_id not in never_replayed
        }
        if not new:
            continue
        if groups and not new.keys() & groups[-1].definitions.keys():
            groups[-1].labels.append(state.label)
        else:
            groups.append(_Group(labels=[state.label]))
        groups[-1].definitions.update(new)
        built |= {(item_id, definition.version) for item_id, definition in new.items()}
    change_sets: list[ReplayedChangeSet] = []
    for group in groups:
        change_sets.append(_change_set(seed.name, group, known))
        known |= group.definitions.keys()
    return tuple(change_sets)


def write_recorded_history(seed: ProcessSeed, states: Sequence[ItemsState]) -> Path | None:
    """Write the change sets `recorded_change_sets` finds as the seed's next history file,
    after the others; the file written, relative to the seed, or `None` if nothing is new.
    `SeedingFailedError` for a seed whose `seed.json` names no history."""
    history_directory = (
        None if seed.directory is None else read_seed_manifest(seed.directory).history
    )
    if seed.directory is None or history_directory is None:
        message = f"The seed {seed.name} names no history folder in its seed.json."
        raise SeedingFailedError(message)
    change_sets = recorded_change_sets(seed, states)
    if not change_sets:
        return None
    folder = seed.directory / history_directory
    folder.mkdir(parents=True, exist_ok=True)
    # Histories replay in file-name order, so the new file is numbered after the others.
    number = len(list(folder.glob(f"*{HISTORY_SUFFIX}"))) + 1
    name = f"items-{change_sets[-1].recorded_change_set_id.replace('-', '')[:12]}"
    history = ChangeSetHistory(
        format=CHANGE_SET_HISTORY_FORMAT,
        exported_from=HistorySource(project=seed.name, model_version=name),
        change_sets=change_sets,
    )
    path = Path(history_directory) / f"{number:02d}-{name}{HISTORY_SUFFIX}"
    (seed.directory / path).write_bytes(history_bytes(history))
    return path


def _change_set(seed_name: str, group: _Group, known: set[str]) -> ReplayedChangeSet:
    definitions = sorted(group.definitions.values(), key=lambda d: (d.kind.value, d.item_id))
    versions = "\n".join(f"{d.item_id}@{d.version}" for d in definitions)
    labels = group.labels
    shown = ", ".join(labels[:_LABELS_SHOWN]) + (
        f" and {len(labels) - _LABELS_SHOWN} more" if len(labels) > _LABELS_SHOWN else ""
    )
    return ReplayedChangeSet(
        recorded_change_set_id=str(uuid.uuid5(_RECORDED_IDS, versions)),
        title=change_set_title(seed_name, ITEMS_DIRECTORY),
        merged=True,
        merge_reason=f"The versions items/ held at {shown}, recorded by dmw-seed-history.",
        items=tuple(
            ReplayedItem(
                kind=definition.kind.value,
                item_id=definition.item_id,
                operation="replace" if definition.item_id in known else "create",
                file=definition.content.decode(),
            )
            for definition in definitions
        ),
    )
