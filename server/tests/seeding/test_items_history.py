"""`dmw-seed-history`: the history a seed replays before its `items/` builds every definition
version `items/` held, so a saved run recorded on any of them imports on a fresh install
(PG-5; items_history.py). Recording writes what the history lacks, once, as a new history
file after the others; consecutive states of different items share one change set, and a
second version of one item starts the next. Fictional seeds only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import ProjectItemKind
from dmw.kernel.json_forms import readable_json_bytes
from dmw.seeding import SeedingFailedError, read_process_seed
from dmw.seeding.history_command import main
from dmw.seeding.items_history import (
    DefinitionFile,
    ItemsState,
    recorded_change_sets,
    seed_folder_state,
    write_recorded_history,
)
from dmw.seeding.process_seed import git_blob_id
from tests.seeding.test_seed_export import _artifact

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

FIRST: Final = "01a1a1c0-0000-7000-8000-000000000001"
SECOND: Final = "01a1a1c0-0000-7000-8000-000000000002"
QUESTION: Final = "01a1a1c0-0000-7000-8000-000000000003"


def _seed(directory: Path, files: dict[str, bytes], *, history: bool = True) -> Path:
    seed = directory / "fictional"
    artifacts = seed / "items" / "artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (artifacts / name).write_bytes(content)
    manifest: dict[str, JsonValue] = {"format": "dmw-seed/2"}
    if history:
        manifest["history"] = "history"
    (seed / "seed.json").write_bytes(readable_json_bytes(manifest))
    return seed


def _recorded(seed: Path) -> list[list[tuple[str, str, str]]]:
    """Per change set of every history file, oldest first: (item, operation, version)."""
    return [
        [
            (item.item_id, item.operation, git_blob_id((item.file or "").encode()))
            for item in change_set.items
        ]
        for history in read_process_seed(seed).history
        for change_set in history.change_sets
    ]


def test_an_edit_is_recorded_once_after_what_the_history_holds(tmp_path: Path) -> None:
    first, second = _artifact(FIRST, "One."), _artifact(SECOND, "Two.")
    seed = _seed(tmp_path, {"first.json": first, "second.json": second})

    assert main(["--seed", str(seed)]) == 0
    edited = _artifact(FIRST, "One, edited.")
    (seed / "items" / "artifacts" / "first.json").write_bytes(edited)
    assert main(["--seed", str(seed)]) == 0
    assert main(["--seed", str(seed)]) == 0, "nothing new: no third file"

    assert sorted(path.name[:3] for path in (seed / "history").iterdir()) == ["01-", "02-"]
    assert _recorded(seed) == [
        [(FIRST, "create", git_blob_id(first)), (SECOND, "create", git_blob_id(second))],
        [(FIRST, "replace", git_blob_id(edited))],
    ]


def test_states_of_different_items_share_a_change_set_and_a_second_version_starts_one(
    tmp_path: Path,
) -> None:
    seed = read_process_seed(_seed(tmp_path, {}))
    versions = {
        name: DefinitionFile(item_id, ProjectItemKind.ARTIFACT, _artifact(item_id, name))
        for name, item_id in (("a1", FIRST), ("b1", SECOND), ("a2", FIRST))
    }
    states = [
        ItemsState("c1", (versions["a1"],)),
        ItemsState("c2", (versions["a1"], versions["b1"])),
        ItemsState("c3", (versions["a2"], versions["b1"])),
        ItemsState("c4", (versions["a1"], versions["b1"])),
    ]

    change_sets = recorded_change_sets(seed, states)

    assert [[item.item_id for item in change_set.items] for change_set in change_sets] == [
        [FIRST, SECOND],
        [FIRST],
    ], "c4 goes back to a version the history then builds"
    assert [change_set.merge_reason for change_set in change_sets] == [
        "The versions items/ held at c1, c2, recorded by dmw-seed-history.",
        "The versions items/ held at c3, recorded by dmw-seed-history.",
    ]
    assert {
        (item.item_id, git_blob_id((item.file or "").encode()))
        for change_set in change_sets
        for item in change_set.items
    } == {(definition.item_id, definition.version) for definition in versions.values()}


def test_a_retired_item_is_recorded_only_where_the_history_created_it(tmp_path: Path) -> None:
    # Spec: an installation may have run a retired item's later versions, so they stay
    # buildable where the history created the item; one it never created is never replayed
    # (a replay doesn't bring back an item the seed retires) and is not recorded
    # (items_history.py).
    folder = _seed(tmp_path, {"first.json": _artifact(FIRST, "Shipped.")})
    assert main(["--seed", str(folder)]) == 0
    retired = [{"item_id": item_id, "kind": "artifact"} for item_id in (FIRST, SECOND)]
    manifest = {"format": "dmw-seed/2", "history": "history", "retired": retired}
    (folder / "seed.json").write_bytes(readable_json_bytes(manifest))
    (folder / "items" / "artifacts" / "first.json").unlink()
    later = ItemsState(
        "c2",
        tuple(
            DefinitionFile(item_id, ProjectItemKind.ARTIFACT, _artifact(item_id, "Later."))
            for item_id in (FIRST, SECOND)
        ),
    )

    change_sets = recorded_change_sets(read_process_seed(folder), [later])

    assert [[item.item_id for item in change_set.items] for change_set in change_sets] == [[FIRST]]


def test_only_definitions_are_recorded(tmp_path: Path) -> None:
    seed = _seed(tmp_path, {"first.json": _artifact(FIRST, "One.")})
    questions = seed / "items" / "competency-questions"
    questions.mkdir()
    (questions / "question.json").write_bytes(
        readable_json_bytes(
            {
                "format": "dmw-competency-question/1",
                "item_id": QUESTION,
                "question": "Is the fictional register complete?",
                "sparql": "ASK {}\n",
                "expected_result": {"kind": "boolean", "value": True},
                "example_answer": "True.",
                "inference": "none",
                "tags": [],
            }
        )
    )

    state = seed_folder_state(read_process_seed(seed))

    assert [definition.item_id for definition in state.definitions] == [FIRST]


def test_a_seed_that_names_no_history_is_refused(tmp_path: Path) -> None:
    seed = read_process_seed(_seed(tmp_path, {"a.json": _artifact(FIRST, "A.")}, history=False))

    with pytest.raises(SeedingFailedError, match="names no history folder"):
        write_recorded_history(seed, (seed_folder_state(seed),))
