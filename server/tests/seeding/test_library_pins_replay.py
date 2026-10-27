"""A recorded change set keeps the library state its project pinned, and its replay on a
fresh server pins the library there first, so a Thread bound to the replay's head resolves
the library's Workflow at that head (PG-5; the RG saved runs failed without it, 27 Oct).
Two servers, fictional data only."""

from __future__ import annotations

import json
import shutil
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import PromptContent
from dmw.kernel.json_forms import readable_json_bytes
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.change_set_history import read_history_folder
from dmw.seeding.library_pins import LibraryPin
from dmw.seeding.loader_change_sets import merge_loader_change_set
from dmw.seeding.seed_export import ItemSelection, export_items
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import (
    CURATOR_EMAIL,
    PASSWORD,
    TestClientTransport,
    running_application,
)

if TYPE_CHECKING:
    from pathlib import Path

LIBRARY: Final = "Fictional library"
PROJECT: Final = "Fictional pinning project"
WORKFLOW: Final = "workflows/improve-this-process.json"
CLOSURE: Final = (
    WORKFLOW,
    "steps/assistant.json",
    "steps/describe-request.json",
    "prompts/assistant.md",
    "skills/dmw-authoring.md",
    "skills/ontology-lookup.md",
)
"""A fictional Workflow and every item it pins: the whole library."""


def _bindings(item_id: str, module: str) -> bytes:
    return readable_json_bytes(
        {
            "content": {"libraries": {}, "module": module, "roles": {}},
            "derived_from": [],
            "format": "dmw-artifact/1",
            "item_id": item_id,
            "media_type": "application/json",
            "name": f"Fictional {module} bindings",
            "schema": "dmw-bindings/1",
        }
    )


def _seeds(root: Path) -> tuple[Path, Path]:
    library = root / "lib"
    for item in CLOSURE:
        (library / "items" / item).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(SEED_DIRECTORY / "items" / item, library / "items" / item)
    (library / "items" / "artifacts").mkdir()
    (library / "seed.json").write_text('{"items": ["items"]}', encoding="utf-8")
    (library / "items" / "artifacts" / "library-bindings.json").write_bytes(
        _bindings("01a153ae-35c1-736a-b530-0000000000b1", "library")
    )
    project = root / "project"
    (project / "items" / "artifacts").mkdir(parents=True)
    (project / "seed.json").write_bytes(
        readable_json_bytes(
            {
                "history": "history",
                "items": ["items"],
                "libraries": [{"project": LIBRARY, "seed": "../lib"}],
            }
        )
    )
    (project / "items" / "artifacts" / "bindings.json").write_bytes(
        _bindings("01a153ae-35c1-736a-b530-0000000000b2", "project")
    )
    return library, project


def _load(api: DmwApiClient, library: Path, project: Path) -> str:
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seed_processes(api, read_process_seed(library), project_name=LIBRARY, user=user)
    seeded = seed_processes(api, read_process_seed(project), project_name=PROJECT, user=user)
    return seeded.project_id


@pytest.mark.mongo_integration
def test_a_replayed_change_set_pins_the_library_its_threads_resolve_through(
    tmp_path: Path,
) -> None:
    library, project = _seeds(tmp_path)
    (tmp_path / "source").mkdir()
    (tmp_path / "fresh").mkdir()
    prompt = PromptContent(kind="prompt", name="A project prompt", text="Say {nothing}.")
    with running_application(tmp_path / "source") as client:
        api = DmwApiClient(TestClientTransport(client))
        project_id = _load(api, library, project)
        proposed = api.propose_change_set(
            project_id,
            "Add a project prompt",
            [{"operation": "create", "content": prompt.model_dump(mode="json")}],
        )
        merge_loader_change_set(api, proposed.change_set.change_set_id, "Fictional.")
        export_items(
            api,
            project_name=PROJECT,
            selection=ItemSelection.parse("all"),
            seed_directory=project,
            with_history=True,
        )

    (history,) = read_history_folder(project / "history")
    (recorded,) = history.change_sets
    assert recorded.library_pins == (LibraryPin(library=LIBRARY, after=None),)

    with running_application(tmp_path / "fresh") as client:
        api = DmwApiClient(TestClientTransport(client))
        project_id = _load(api, library, project)
        replay = next(
            change_set
            for change_set in api.change_sets(project_id, state="merged")
            if change_set.title == recorded.replay_title
        )
        read = api.json("GET", f"/content/change-sets/{replay.change_set_id}")
        assert isinstance(read, dict)
        collection = api.project_content(project_id).latest_version.split("@", 1)[0]
        library_id = api.project_named(LIBRARY).id
        version = api.project_content(library_id).latest_version.split("@", 1)[1]
        workflow = next(
            entry.reference
            for entry in api.items(library_id, version)
            if entry.name == json.loads((library / "items" / WORKFLOW).read_text("utf-8"))["name"]
        )

        started = api.json(
            "POST",
            f"/projects/{project_id}/threads",
            json_body={
                "title": "A Thread on the replay's head",
                "workflow": workflow,
                "bindings": {
                    "content_version": f"{collection}@{read['head']}",
                    "corpus_version": None,
                    "subject": None,
                },
                "settings": None,
                "client_request_id": "library-pins-replay",
            },
        )

    assert isinstance(started, dict)
    assert started["thread_id"]
