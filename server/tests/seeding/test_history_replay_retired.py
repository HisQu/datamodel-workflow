"""A history replay leaves out a recorded replace of an item the seed retires that the project
no longer holds: the project removed it, and a removed item comes back only as draft or active.
An item the change set itself creates is kept, with every revision of it: a fresh install
builds it there (saved_run_seeding.py). File reads only: a stand-in answers that the project
holds no item. Fictional items only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, cast

from dmw.seeding.saved_run_seeding import _without_removed
from dmw.seeding.saved_runs import ReplayedChangeSet, ReplayedItem, ReplayedRevision
from tests.seeding.test_seed_export import _artifact

if TYPE_CHECKING:
    from dmw.seeding.api_client import DmwApiClient

KEPT: Final = "01a1a1c0-0000-7000-8000-0000000000a1"
RETIRED: Final = "01a1a1c0-0000-7000-8000-0000000000a2"


class _HoldsNothing:
    """The project as the replay finds it: it holds none of the items."""

    def item_reference(self, project_id: str, item_id: str) -> str | None:  # noqa: ARG002
        return None


def _item(item_id: str, operation: str, text: str) -> ReplayedItem:
    return ReplayedItem.model_validate(
        {
            "kind": "artifact",
            "item_id": item_id,
            "operation": operation,
            "file": _artifact(item_id, text).decode(),
        }
    )


def _change_set(*revisions: tuple[ReplayedItem, ...]) -> ReplayedChangeSet:
    return ReplayedChangeSet(
        recorded_change_set_id="01a1a1c0-0000-7000-8000-0000000000c1",
        title="Fictional change",
        merged=True,
        merge_reason="Fictional.",
        items=revisions[-1],
        revisions=tuple(ReplayedRevision(items=items) for items in revisions),
    )


def test_a_replace_of_a_retired_item_the_project_removed_is_left_out() -> None:
    recorded = _change_set(
        (_item(KEPT, "replace", "Kept."), _item(RETIRED, "replace", "Deprecated."))
    )

    replayed = _without_removed(
        cast("DmwApiClient", _HoldsNothing()), "project", recorded, frozenset({RETIRED})
    )

    assert [item.item_id for item in replayed.items] == [KEPT]
    assert [[item.item_id for item in revision.items] for revision in replayed.revisions] == [
        [KEPT]
    ]


def test_a_retired_item_the_change_set_creates_and_revises_is_kept() -> None:
    # As the exporter records a change set that created an item and revised it: the first
    # revision creates it, a later one replaces it; its final items create it.
    recorded = _change_set(
        (_item(RETIRED, "create", "First."),), (_item(RETIRED, "replace", "Revised."),)
    )
    recorded = recorded.model_copy(update={"items": (_item(RETIRED, "create", "Revised."),)})

    replayed = _without_removed(
        cast("DmwApiClient", _HoldsNothing()), "project", recorded, frozenset({RETIRED})
    )

    assert replayed == recorded
