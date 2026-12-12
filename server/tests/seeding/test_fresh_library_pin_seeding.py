"""Fresh project seeding with library pins: a project seed whose `items/` layer pins items of a
library named in `seed.json` (`libraries`) resolves those pins on a fresh load because its new
bindings artifact carries those library pins in the same commit (`library_pins.py`, PG-5), while
a seed without `libraries` loads unchanged. Fictional library and project only."""

from __future__ import annotations

import shutil
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import ProjectBindings
from dmw.content.public.definitions import parse_definition, serialise_definition
from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import read_item_file
from dmw.kernel.json_forms import readable_json_bytes
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.process_seed import git_blob_id
from dmw.seeding.seed_repin import LIMITS
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import (
    CURATOR_EMAIL,
    PASSWORD,
    TestClientTransport,
    running_application,
)

if TYPE_CHECKING:
    from pathlib import Path

LIBRARY: Final = "Fictional step library"
PROJECT: Final = "Fictional fresh pinning project"
LIB_BINDINGS_ID: Final = "01a26bb0-0001-7000-8000-000000000001"
PROJECT_BINDINGS_ID: Final = "01a26bb0-0002-7000-8000-000000000002"
NOTE_ID: Final = "01a26bb0-0003-7000-8000-000000000003"
WORKFLOW_ID: Final = "01a26bb0-0004-7000-8000-000000000004"
STEP_FILE: Final = SEED_DIRECTORY / "items" / "steps" / "describe-request.json"


def _bindings(item_id: str, module: str, roles: dict[str, str]) -> bytes:
    return readable_json_bytes(
        {
            "content": {"libraries": {}, "module": module, "roles": roles},
            "derived_from": [],
            "description": f"Bindings for the fictional {module}.",
            "format": "dmw-artifact/1",
            "item_id": item_id,
            "media_type": "application/json",
            "name": f"Fictional {module} bindings",
            "schema": "dmw-bindings/1",
        }
    )


def _note_artifact(item_id: str) -> bytes:
    return readable_json_bytes(
        {
            "content": {"note": "kept role target"},
            "derived_from": [],
            "description": "A fictional artifact bound by role.",
            "format": "dmw-artifact/1",
            "item_id": item_id,
            "media_type": "application/json",
            "name": "Fictional note",
            "schema": "fictional-note/1",
        }
    )


def _workflow_pinning_step(step_ref: str) -> bytes:
    raw = readable_json_bytes(
        {
            "derived_from": None,
            "description": "Collects a short note using the library's describe step.",
            "exports": {"comment": {"from_step": "describe", "part": "comment"}},
            "format": "dmw-workflow/2",
            "item_id": WORKFLOW_ID,
            "name": "Ask via library step",
            "steps": [
                {
                    "input_bindings": {},
                    "key": "describe",
                    "role": "main",
                    "start": "automatic",
                    "step": step_ref,
                }
            ],
            "structure": {"kind": "sequence"},
        }
    )
    stored = parse_definition(raw)
    return serialise_definition(stored.item_id, stored.content, LIMITS)


def _build_seeds(root: Path) -> tuple[Path, Path]:
    library = root / "lib"
    (library / "items" / "steps").mkdir(parents=True)
    (library / "items" / "artifacts").mkdir(parents=True)
    copied_step = library / "items" / "steps" / STEP_FILE.name
    shutil.copy(STEP_FILE, copied_step)
    step_bytes = copied_step.read_bytes()
    step_id = parse_definition(step_bytes).item_id
    step_ref = f"{step_id}@{git_blob_id(step_bytes)}"
    (library / "items" / "artifacts" / "library-bindings.json").write_bytes(
        _bindings(LIB_BINDINGS_ID, "library", {})
    )
    (library / "seed.json").write_bytes(readable_json_bytes({"items": ["items"]}))

    project = root / "project"
    (project / "items" / "artifacts").mkdir(parents=True)
    (project / "items" / "workflows").mkdir(parents=True)
    (project / "items" / "artifacts" / "bindings.json").write_bytes(
        _bindings(PROJECT_BINDINGS_ID, "project", {"note_artifact": NOTE_ID})
    )
    (project / "items" / "artifacts" / "note.json").write_bytes(_note_artifact(NOTE_ID))
    (project / "items" / "workflows" / "ask-via-library-step.json").write_bytes(
        _workflow_pinning_step(step_ref)
    )
    (project / "seed.json").write_bytes(
        readable_json_bytes(
            {
                "items": ["items"],
                "libraries": [{"project": LIBRARY, "seed": "../lib"}],
            }
        )
    )
    return library, project


@pytest.mark.mongo_integration
def test_fresh_project_seed_with_library_step_pins_loads_and_stays_idempotent(
    tmp_path: Path,
) -> None:
    library, project = _build_seeds(tmp_path)
    app_dir = tmp_path / "app"
    app_dir.mkdir()
    with running_application(app_dir) as client:
        api = DmwApiClient(TestClientTransport(client))
        user = api.log_in(CURATOR_EMAIL, PASSWORD)
        lib_report = seed_processes(
            api, read_process_seed(library), project_name=LIBRARY, user=user
        )
        assert lib_report.library_pins == ()
        lib_bindings_ref = api.item_reference(lib_report.project_id, LIB_BINDINGS_ID)
        assert lib_bindings_ref is not None
        lib_bindings = read_item_file(api.item_file(lib_bindings_ref)).content
        assert isinstance(lib_bindings, ArtifactContent)
        assert ProjectBindings.model_validate(lib_bindings.content).libraries == {}

        lib_latest = api.project_content(lib_report.project_id).latest_version
        first = seed_processes(api, read_process_seed(project), project_name=PROJECT, user=user)

        assert first.project_created
        assert first.items_added == 3
        assert len(first.merged_change_set_ids) == 1
        assert first.library_pins == (f"{LIBRARY} at {lib_latest}",)
        assert api.item_reference(first.project_id, WORKFLOW_ID) is not None
        bindings_ref = api.item_reference(first.project_id, PROJECT_BINDINGS_ID)
        assert bindings_ref is not None
        stored = read_item_file(api.item_file(bindings_ref)).content
        assert isinstance(stored, ArtifactContent)
        parsed = ProjectBindings.model_validate(stored.content)
        assert parsed.libraries == {lib_report.project_id: lib_latest}
        assert parsed.roles == {"note_artifact": NOTE_ID}

        second = seed_processes(api, read_process_seed(project), project_name=PROJECT, user=user)

        assert second.project_id == first.project_id
        assert (second.items_added, second.items_present) == (0, 3)
        assert second.merged_change_set_ids == ()
        assert second.library_pins == (f"{LIBRARY} at {lib_latest}",)
