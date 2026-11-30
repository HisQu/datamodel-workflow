"""Spec: a history replay never takes an item back (history_versions.py). A recorded change set
is replayed on the versions recorded before it; the project is past it when its items are at its
own or later recorded versions; a newer version than its base stops the load. Versions compare
as the server stores them. Fictional data, no server.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import read_item_file
from dmw.kernel.json_forms import compact_json_text, readable_json_text
from dmw.seeding.change_set_history import ChangeSetHistory, HistorySource
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.history_versions import RecordedVersions, Standing
from dmw.seeding.saved_runs import ReplayedChangeSet, ReplayedItem
from tests.seed.seed_files import ITEMS_DIRECTORY

if TYPE_CHECKING:
    from collections.abc import Callable

ITEM = "01a00000-0000-7000-8000-0000000000a1"
OTHER = "01a00000-0000-7000-8000-0000000000a2"
_FIXTURE = json.loads((ITEMS_DIRECTORY / "artifacts/register-abbreviations.json").read_bytes())


def _file(item_id: str, name: str, *, compact: bool = False) -> str:
    """An item file of `item_id` named `name`; `compact` writes the same content another way,
    as an older server did."""
    content = {**_FIXTURE["content"], "name": name}
    file = {**_FIXTURE, "item_id": item_id, "content": content}
    return compact_json_text(file) if compact else readable_json_text(file)


def _change_set(number: int, *files: tuple[str, str]) -> ReplayedChangeSet:
    return ReplayedChangeSet(
        recorded_change_set_id=f"01a00000-0000-7000-8000-00000000000{number}",
        title=f"Fictional change {number}",
        merged=True,
        merge_reason="Fictional.",
        items=tuple(
            ReplayedItem(kind="artifact", item_id=item_id, operation="replace", file=text)
            for item_id, text in files
        ),
    )


def _recorded(*change_sets: ReplayedChangeSet) -> RecordedVersions:
    return RecordedVersions.of(
        (
            ChangeSetHistory(
                format="dmw-change-set-history/1",
                exported_from=HistorySource(project="Fictional", model_version="fictional"),
                change_sets=change_sets,
            ),
        )
    )


FIRST = _change_set(1, (ITEM, _file(ITEM, "one")), (OTHER, _file(OTHER, "x")))
SECOND = _change_set(2, (ITEM, _file(ITEM, "two")))
THIRD = _change_set(3, (ITEM, _file(ITEM, "three")), (OTHER, _file(OTHER, "y")))
RECORDED = _recorded(FIRST, SECOND, THIRD)
RECORDED_HISTORIES = (
    ChangeSetHistory(
        format="dmw-change-set-history/1",
        exported_from=HistorySource(project="Fictional", model_version="fictional"),
        change_sets=(FIRST, SECOND, THIRD),
    ),
)


def _version(item_id: str, text: str) -> str | None:
    """The version a project holds when its item is at the file `text`."""
    ((_position, version),) = _recorded(_change_set(9, (item_id, text))).by_item[item_id]
    return version


def _at(*files: tuple[str, str]) -> dict[str, str | None]:
    return {item_id: _version(item_id, text) for item_id, text in files}


def _held(*files: tuple[str, str]) -> Callable[[str], frozenset[str | None]]:
    """The stand-in for every version the project ever held of an item."""
    return lambda _item_id: frozenset(_version(item_id, text) for item_id, text in files)


def test_a_change_set_is_replayed_on_its_base() -> None:
    one = (ITEM, _file(ITEM, "one"))
    assert RECORDED.standing(SECOND, _at(one), _held(one)) is Standing.BASE
    half_written = _at((ITEM, _file(ITEM, "three")), (OTHER, _file(OTHER, "x")))
    assert RECORDED.standing(THIRD, half_written, _held()) is Standing.BASE


def test_a_project_at_its_own_or_later_recorded_versions_is_past_it() -> None:
    current = _at((ITEM, _file(ITEM, "three")), (OTHER, _file(OTHER, "y")))

    assert RECORDED.standing(FIRST, current, _held()) is Standing.PAST
    assert RECORDED.standing(SECOND, current, _held()) is Standing.PAST
    assert RECORDED.standing(THIRD, current, _held()) is Standing.PAST


def test_a_seed_loaded_again_is_past_its_history() -> None:
    """A second load of the same seed finds its `items/` versions and the items it retired
    gone: the seed's last word on them, after every recorded change set."""
    latest = read_item_file(_file(ITEM, "items/").encode())
    recorded = RecordedVersions.of(RECORDED_HISTORIES, (latest,), (OTHER,))
    loaded = {ITEM: _version(ITEM, _file(ITEM, "items/")), OTHER: None}

    assert recorded.standing(FIRST, loaded, _held()) is Standing.PAST
    assert recorded.standing(THIRD, loaded, _held()) is Standing.PAST


def test_a_version_made_after_its_base_is_never_replaced() -> None:
    """The project held the change set's base and made a newer version since: the change
    set is left out (and the report names it), never replayed over it."""
    held = _held((ITEM, _file(ITEM, "one")), (ITEM, _file(ITEM, "someone's")))

    assert RECORDED.standing(SECOND, _at((ITEM, _file(ITEM, "someone's"))), held) is (Standing.PAST)


@pytest.mark.parametrize(
    ("change_set", "current", "held"),
    [
        (
            THIRD,
            _at((ITEM, _file(ITEM, "someone's")), (OTHER, _file(OTHER, "x"))),
            _held((ITEM, _file(ITEM, "two")), (ITEM, _file(ITEM, "someone's"))),
        ),
        (
            FIRST,
            {**_at((ITEM, _file(ITEM, "two"))), OTHER: None},
            _held(),
        ),
    ],
    ids=["made after its base", "later recorded"],
)
def test_newer_versions_beside_ones_at_its_base_stop_the_load(
    change_set: ReplayedChangeSet,
    current: dict[str, str | None],
    held: Callable[[str], frozenset[str | None]],
) -> None:
    """Replaying it would replace the newer versions; leaving it out would skip the rest."""
    with pytest.raises(SeedingFailedError, match="newer versions"):
        RECORDED.standing(change_set, current, held)


def test_a_version_no_record_holds_goes_with_the_rest_of_its_change_set() -> None:
    """The loader's own items, written before the histories (a project's core), or RDF the
    server stores canonical: nothing shows such a version is newer or older, so the change
    set's other items decide."""
    loaders = (ITEM, _file(ITEM, "loader's"))
    assert RECORDED.standing(SECOND, _at(loaders), _held(loaders)) is Standing.BASE
    at_base = _at(loaders, (OTHER, _file(OTHER, "x")))
    assert RECORDED.standing(THIRD, at_base, _held()) is Standing.BASE
    loaded_again = _at((ITEM, _file(ITEM, "loader's")), (OTHER, _file(OTHER, "y")))
    assert RECORDED.standing(FIRST, loaded_again, _held()) is Standing.PAST


def test_a_file_an_older_server_wrote_is_the_version_the_server_stores_of_it() -> None:
    """The DMW library's history records files in older forms that the server stores
    upgraded, and an upgraded form can equal a later recorded file: the item is at the change
    set's base, not past it."""
    older = _change_set(1, (ITEM, _file(ITEM, "one", compact=True)))
    later = _change_set(3, (ITEM, _file(ITEM, "one")))
    recorded = _recorded(older, SECOND, later)
    stored = _at((ITEM, _file(ITEM, "one")))

    assert recorded.standing(SECOND, stored, _held()) is Standing.BASE
