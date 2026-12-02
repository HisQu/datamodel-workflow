"""`dmw-seed-export`: merged items become a seed again, byte for byte and with where each
version came from, so processes authored in DMW are reusable. Fictional seeds and people
only."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.public.versioning import canonical_json_bytes
from dmw.seeding import (
    DmwApiClient,
    SeedingFailedError,
    change_set_history,
    read_process_seed,
    seed_processes,
)
from dmw.seeding.api_client import (
    ItemEntry,
    ItemVersionOrigin,
    ProjectContentSummary,
    ProjectSummary,
)
from dmw.seeding.process_seed import git_blob_id
from dmw.seeding.saved_runs import ReplayedChangeSet, ReplayedItem
from dmw.seeding.seed_export import PROVENANCE_FILE, ItemSelection, export_items
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import (
    CURATOR_EMAIL,
    PASSWORD,
    TestClientTransport,
    running_application,
)

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient
    from pydantic import JsonValue

PROJECT_NAME: Final = "Fictional demo"
ANNOTATE_AND_MODEL: Final = "01a153ae-35c1-736a-b530-cd9b75a3865e"
PROPOSE_MODEL_CHANGE_STEP: Final = "01a153ae-35c1-736a-b530-cd938d9a4980"
REGISTER_ABBREVIATIONS: Final = "01a153ae-35c1-736a-b530-cd848cb298b5"
"""Read by a floating selector of the expand step, two Workflows down."""


def _item_id_of(path: Path) -> str:
    return str(json.loads(path.read_bytes())["item_id"])


@pytest.mark.mongo_integration
def test_an_exported_seed_holds_the_merged_items_exactly_and_loads_again(
    client: TestClient, tmp_path: Path
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seeded = seed_processes(
        api, read_process_seed(SEED_DIRECTORY), project_name=PROJECT_NAME, user=user
    )
    exported_directory = tmp_path / "exported"

    report = export_items(
        api,
        project_name=PROJECT_NAME,
        selection=ItemSelection.parse("all"),
        seed_directory=exported_directory,
    )

    original = read_process_seed(SEED_DIRECTORY)
    exported = read_process_seed(exported_directory)
    assert {item.file.item_id for item in exported.items} == {
        item.file.item_id for item in original.items
    }
    assert {item.file.item_id: item.blob for item in exported.items if item.stored_as_written} == {
        item.file.item_id: item.blob for item in original.items if item.stored_as_written
    }
    for written in report.items:
        assert (
            git_blob_id((exported_directory / written.path).read_bytes())
            == (written.entry.reference.partition("@")[2])
        )
    provenance = json.loads((exported_directory / PROVENANCE_FILE).read_bytes())
    assert provenance["format"] == "dmw-seed-provenance/1"
    for item_id, entry in provenance["items"].items():
        assert entry["made_by"]["change_set_id"] in seeded.merged_change_set_ids, item_id
        assert entry["made_by"]["thread"] is None  # seeded by a person, not from a Thread
        assert entry["exported_from"]["project"] == PROJECT_NAME

    second_server = tmp_path / "second-server"
    second_server.mkdir()
    with running_application(second_server) as other_client:
        other = DmwApiClient(TestClientTransport(other_client))
        other_user = other.log_in(CURATOR_EMAIL, PASSWORD)
        copy = seed_processes(other, exported, project_name=PROJECT_NAME, user=other_user)
        for item in exported.items:
            item_id = str(item.file.item_id)
            assert other.item_reference(copy.project_id, item_id) == api.item_reference(
                seeded.project_id, item_id
            )


@pytest.mark.mongo_integration
def test_a_workflow_is_exported_with_everything_it_names(
    client: TestClient, tmp_path: Path
) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seed_processes(api, read_process_seed(SEED_DIRECTORY), project_name=PROJECT_NAME, user=user)

    report = export_items(
        api,
        project_name=PROJECT_NAME,
        selection=ItemSelection.parse(f"with-dependencies:{ANNOTATE_AND_MODEL}"),
        seed_directory=tmp_path / "annotate-and-model",
    )

    exported = {item.entry.item_id for item in report.items}
    assert {ANNOTATE_AND_MODEL, PROPOSE_MODEL_CHANGE_STEP, REGISTER_ABBREVIATIONS} <= exported
    unrelated = _item_id_of(
        SEED_DIRECTORY / "items" / "workflows" / "draft-competency-questions.json"
    )
    assert unrelated not in exported


class _FakeApi:
    """The reads an export makes, over fixed fictional items."""

    def __init__(self, files: dict[str, bytes], *, wrong_blob: bool = False) -> None:
        self._entries = [
            ItemEntry(
                kind="artifact",
                item_id=item_id,
                name=f"Fictional notes {number}",
                reference=f"{item_id}@{'a' * 40 if wrong_blob else git_blob_id(content)}",
            )
            for number, (item_id, content) in enumerate(files.items())
        ]
        self._files = {entry.reference: files[entry.item_id] for entry in self._entries}

    def library_named(self, name: str) -> ProjectSummary:
        assert name == PROJECT_NAME
        return ProjectSummary(id="project-1", name=PROJECT_NAME)

    def project_content(self, project_id: str) -> ProjectContentSummary:
        assert project_id == "project-1"
        return ProjectContentSummary(latest_version=f"{COLLECTION}@{'c' * 40}")

    def items(self, project_id: str, version: str) -> list[ItemEntry]:
        assert (project_id, version) == ("project-1", "c" * 40)
        return self._entries

    def item_file(self, reference: str) -> bytes:
        return self._files[reference]

    def item_origins(self, project_id: str, item_id: str, version: str) -> list[ItemVersionOrigin]:
        del project_id, item_id, version
        return []


def _artifact(item_id: str, text: str) -> bytes:
    """A JSON artifact file in its stored form."""
    return canonical_json_bytes(
        {
            "content": {"text": text},
            "derived_from": [],
            "format": "dmw-artifact/1",
            "item_id": item_id,
            "media_type": "application/json",
            "name": "Fictional notes",
            "schema": "dmw-fictional-notes/1",
        }
    )


COLLECTION: Final = "01a153ae-35c1-736a-b530-0000000000c0"
FIRST: Final = "01a153ae-35c1-736a-b530-000000000001"
SECOND: Final = "01a153ae-35c1-736a-b530-000000000002"


def test_a_file_that_is_not_the_version_it_names_is_refused(tmp_path: Path) -> None:
    api = cast("DmwApiClient", _FakeApi({FIRST: _artifact(FIRST, "a")}, wrong_blob=True))
    with pytest.raises(SeedingFailedError, match="not the version it names"):
        export_items(
            api,
            project_name=PROJECT_NAME,
            selection=ItemSelection.parse("all"),
            seed_directory=tmp_path,
        )


def test_an_item_already_in_the_seed_keeps_its_file_and_names_follow_dependencies(
    tmp_path: Path,
) -> None:
    kept = tmp_path / "items" / "artifacts" / "kept-name.json"
    kept.parent.mkdir(parents=True)
    kept.write_bytes(_artifact(FIRST, "older"))
    files = {FIRST: _artifact(FIRST, f"names {SECOND}"), SECOND: _artifact(SECOND, "b")}
    api = cast("DmwApiClient", _FakeApi(files))

    report = export_items(
        api,
        project_name=PROJECT_NAME,
        selection=ItemSelection.parse(f"with-dependencies:{FIRST}"),
        seed_directory=tmp_path,
    )

    assert sorted(item.path.as_posix() for item in report.items) == [
        "items/artifacts/fictional-notes-1.json",
        "items/artifacts/kept-name.json",
    ]
    assert kept.read_bytes() == files[FIRST]
    provenance = json.loads((tmp_path / PROVENANCE_FILE).read_bytes())["items"]
    assert provenance[FIRST]["made_by"] is None
    assert provenance[SECOND]["file"] == "items/artifacts/fictional-notes-1.json"


def test_the_item_folders_seed_json_names_are_honoured(tmp_path: Path) -> None:
    (tmp_path / "seed.json").write_text('{"items": ["items", "derived/items"]}', encoding="utf-8")
    derived = tmp_path / "derived" / "items" / "artifacts" / "derived-notes.json"
    derived.parent.mkdir(parents=True)
    derived.write_bytes(_artifact(FIRST, "older"))
    files = {FIRST: _artifact(FIRST, "newer"), SECOND: _artifact(SECOND, "b")}

    report = export_items(
        cast("DmwApiClient", _FakeApi(files)),
        project_name=PROJECT_NAME,
        selection=ItemSelection.parse("all"),
        seed_directory=tmp_path,
    )

    assert sorted(item.path.as_posix() for item in report.items) == [
        "derived/items/artifacts/derived-notes.json",
        "items/artifacts/fictional-notes-1.json",
    ]
    assert derived.read_bytes() == files[FIRST]
    assert read_process_seed(tmp_path).items[0].file.item_id is not None


@pytest.mark.parametrize("text", ["", "kind:planet", "id:not-an-id", "everything"])
def test_a_selection_names_known_forms_only(text: str) -> None:
    with pytest.raises(SeedingFailedError, match="selects no items"):
        ItemSelection.parse(text)


def test_selection_terms_add_up() -> None:
    selection = ItemSelection.parse(f"kind:tool, id:{FIRST},with-dependencies:{SECOND}")
    assert selection.kinds == {"tool"}
    assert selection.item_ids == {FIRST}
    assert selection.with_dependencies == {SECOND}
    assert not selection.everything


def _bindings(item_id: str, libraries: dict[str, JsonValue]) -> bytes:
    return canonical_json_bytes(
        {
            "content": {"libraries": libraries, "module": "project", "roles": {}},
            "derived_from": [],
            "format": "dmw-artifact/1",
            "item_id": item_id,
            "media_type": "application/json",
            "name": "Fictional bindings",
            "schema": "dmw-bindings/1",
        }
    )


def test_a_project_seed_gets_its_bindings_without_the_servers_library_pins(
    tmp_path: Path,
) -> None:
    (tmp_path / "seed.json").write_text(
        '{"items": ["items"], "libraries": [{"project": "Fictional library", "seed": "../lib"}]}',
        encoding="utf-8",
    )
    pinned: dict[str, JsonValue] = {
        "01a153ae-35c1-736a-b530-0000000000aa": f"{COLLECTION}@{'d' * 40}"
    }
    files = {FIRST: _bindings(FIRST, pinned), SECOND: _artifact(SECOND, "b")}

    report = export_items(
        cast("DmwApiClient", _FakeApi(files)),
        project_name=PROJECT_NAME,
        selection=ItemSelection.parse("all"),
        seed_directory=tmp_path,
    )

    written = {item.entry.item_id: tmp_path / item.path for item in report.items}
    assert written[FIRST].read_bytes() == _bindings(FIRST, {})
    assert written[SECOND].read_bytes() == files[SECOND]


ORIGINAL: Final = "01a153ae-35c1-736a-b530-0000000000e1"
REPLAY: Final = "01a153ae-35c1-736a-b530-0000000000e2"
NEW: Final = "01a153ae-35c1-736a-b530-0000000000e3"
LOADER: Final = "01a153ae-35c1-736a-b530-0000000000e4"


def _commit(number: int) -> str:
    """A fictional merge commit ID, numbered in merge order."""
    return f"c{number}".ljust(40, "0")


def test_a_history_leaves_out_replays_of_change_sets_an_earlier_history_holds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A server that loaded the seed replayed its history under new change set IDs, and the
    loader made its own change sets; only the change sets merged there since are new."""
    replayed = ReplayedChangeSet(
        recorded_change_set_id=REPLAY,
        title=f"Add the notes (saved run {ORIGINAL})",
        merged=True,
        merge_reason="Fictional.",
        items=(ReplayedItem(kind="artifact", item_id=FIRST, operation="create", file="a"),),
    )
    new = replayed.model_copy(update={"recorded_change_set_id": NEW, "title": "Revise the notes"})
    loader = replayed.model_copy(
        update={"recorded_change_set_id": LOADER, "title": "Seed fictional: items"}
    )
    by_id = {
        change_set.recorded_change_set_id: change_set for change_set in (replayed, loader, new)
    }
    monkeypatch.setattr(
        change_set_history,
        "recorded_change_set",
        lambda _api, change_set_id, _heads: by_id[change_set_id],
    )
    monkeypatch.setattr(
        change_set_history, "_merge_order", lambda *_: {_commit(1): 0, _commit(2): 1, _commit(3): 2}
    )
    origins = {
        FIRST: [
            ItemVersionOrigin.model_validate(
                {
                    "reference": f"{FIRST}@{'1' * 40}",
                    "introduced_in": f"{COLLECTION}@{_commit(number)}",
                    "made_by": {
                        "change_set_id": change_set_id,
                        "thread": None,
                        "workflow": None,
                        "origin_entries": [],
                    },
                }
            )
            for number, change_set_id in ((1, REPLAY), (3, LOADER), (2, NEW))
        ]
    }
    earlier = replayed.model_copy(
        update={"recorded_change_set_id": ORIGINAL, "title": "Add the notes"}
    )

    history = change_set_history.export_history(
        cast("DmwApiClient", None),
        project_id="project-1",
        project_name=PROJECT_NAME,
        model_version=_commit(3),
        origins=origins,
        keeps=lambda _kind, _item_id: True,
        recorded_before={ORIGINAL},
        recorded_titles={earlier.replay_title},
        loader_title_prefix="Seed fictional: ",
    )

    assert [change_set.recorded_change_set_id for change_set in history.change_sets] == [NEW]
