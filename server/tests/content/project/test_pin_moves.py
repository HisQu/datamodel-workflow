"""Moving dependents' pins (#282): when an item has a new version, every item that pins another
version of it pins the new one, and every item that pins one of those moves with it (step →
Workflow), while lineage and items that reach nothing changed stay. On the shipped library's
own items; the fingerprint is a stand-in, as the store's is injected."""

from __future__ import annotations

import hashlib
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.pin_moves import HeldVersion, moved_dependents
from dmw.content.public.definitions import (
    ReferencePurpose,
    parse_definition,
    structured_references,
)
from dmw.content.public.process import core_types
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.seeding.process_seed import git_blob_id
from dmw.seeding.seed_repin import _definition_files

if TYPE_CHECKING:
    from dmw.content.project.item_contents import AnyItemContent

LIBRARY: Final = Path(__file__).resolve().parents[3] / "seed" / "library" / "items"
REFERENCE: Final = ItemId.parse("01a15806-d722-75c5-a78e-28c59ae9f530")
"""The library's artifact "process formats", the reference file the skill "DMW authoring"
bundles at an exact version; steps pin the skill, Workflows the steps."""
SKILL: Final = ItemId.parse("01a15806-d722-75c5-a78e-28c3d76da4f4")
NEW_REFERENCE_VERSION: Final = GitObjectId.parse("0" * 39 + "1")


@cache
def _library() -> dict[ItemId, HeldVersion]:
    items = {}
    for path in _definition_files(LIBRARY):
        stored = parse_definition(path.read_bytes())
        items[stored.item_id] = HeldVersion(
            GitObjectId.parse(git_blob_id(path.read_bytes())), stored.content
        )
    return items


def _fingerprint(item_id: ItemId, content: AnyItemContent) -> GitObjectId:
    digest = hashlib.sha1(
        f"{item_id}{content.model_dump_json()}".encode(), usedforsecurity=False
    ).hexdigest()
    return GitObjectId.parse(digest)


def _pins(content: AnyItemContent, *, purpose: ReferencePurpose) -> set[VersionRef]:
    return {
        VersionRef.parse(reference)
        for _path, reference in structured_references(
            content, {}, purpose=purpose, types=core_types()
        )
    }


def test_the_items_pinning_an_older_version_and_their_workflows_move_to_the_new_one() -> None:
    items = _library()
    pinning_reference = {
        item_id
        for item_id, held in items.items()
        if any(
            pin.item_id == REFERENCE for pin in _pins(held.content, purpose=ReferencePurpose.RUN)
        )
    }
    assert SKILL in pinning_reference

    moved = moved_dependents(
        items, {REFERENCE: NEW_REFERENCE_VERSION}, _fingerprint, types=core_types()
    )

    for item_id in pinning_reference:
        pins = _pins(moved[item_id].content, purpose=ReferencePurpose.RUN)
        assert VersionRef(REFERENCE, NEW_REFERENCE_VERSION) in pins
    old = {VersionRef(item_id, items[item_id].blob) for item_id in moved}
    for item_id, held in items.items():
        content = moved[item_id].content if item_id in moved else held.content
        stale = _pins(content, purpose=ReferencePurpose.RUN) & old
        assert not stale, f"{item_id} still pins a moved item's old version"
        if item_id not in moved:
            assert not _pins(held.content, purpose=ReferencePurpose.RUN) & old
    workflows = {i for i in moved if isinstance(items[i].content, WorkflowContent)}
    assert workflows - pinning_reference, "the move reaches the Workflows that run the moved steps"
    for item_id, version in moved.items():
        lineage = _pins(items[item_id].content, purpose=ReferencePurpose.EVERY) - _pins(
            items[item_id].content, purpose=ReferencePurpose.RUN
        )
        assert lineage <= _pins(version.content, purpose=ReferencePurpose.EVERY)


def test_nothing_moves_when_every_pin_names_the_version_the_item_has() -> None:
    items = _library()
    current = {REFERENCE: items[REFERENCE].blob}

    assert moved_dependents(items, current, _fingerprint, types=core_types()) == {}
