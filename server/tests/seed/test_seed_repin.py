"""`dmw-seed-repin`: a seed's definitions are canonical and pin each other's current versions,
read as the server reads them (C1-01, K2), layer by layer. Fictional content only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.definition_files import serialise_definition
from dmw.content.process.workflows import WorkflowContent
from dmw.kernel.ids import ItemId
from dmw.seeding.process_seed import git_blob_id
from dmw.seeding.seed_repin import LIMITS, pins_moved, repin_seed, seed_problems
from tests.content.fictional_definitions import note_step

if TYPE_CHECKING:
    from dmw.content.process.steps import StepContent

SEEDS: Final = Path(__file__).resolve().parents[2] / "seed"
SHIPPED_SEEDS: Final = (
    "processes",
    "library",
    "annual-reports",
    "rg",
    "text-corpus",
    "dmw-process-ontology",
)
STEP_ID: Final = ItemId.parse("019a1111-0000-7000-8000-0000000000a1")
STALE: Final = f"{STEP_ID}@{'1' * 40}"


def _workflow(step: str) -> WorkflowContent:
    return WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Note it",
            "description": "Runs the note step.",
            "structure": {"kind": "sequence"},
            "steps": [
                {
                    "key": "note",
                    "step": step,
                    "role": "main",
                    "start": "on_request",
                    "input_bindings": {},
                }
            ],
            "exports": {},
            "derived_from": None,
        }
    )


def _write(path: Path, content: bytes) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return content


def _step_file(name: str) -> bytes:
    note: StepContent = note_step(name, "text", "a note")
    return serialise_definition(STEP_ID, note, LIMITS)


def _pinned_step(path: Path) -> str:
    return str(json.loads(path.read_bytes())["steps"][0]["step"])


@pytest.mark.parametrize("seed", SHIPPED_SEEDS)
def test_every_shipped_seed_is_canonical_and_pinned_to_current_versions(seed: str) -> None:
    """Spec: a seed file pins the right version only if both files are canonical (K2)."""
    assert seed_problems(SEEDS / seed) == []


def test_a_pin_moves_but_text_that_looks_like_one_stays() -> None:
    """Spec: C1-01, K2; ADR-0032 D8: a Workflow's `step` is a pin and moves to the step's current
    version; a text default typed as that version is no pin and keeps its bytes."""
    new_blob = "2" * 40
    versions = {str(STEP_ID): new_blob}
    workflow_file = serialise_definition(ItemId.generate(), _workflow(STALE), LIMITS)
    text_file = serialise_definition(ItemId.generate(), note_step("Note", "text", STALE), LIMITS)

    moved = json.loads(pins_moved(workflow_file, versions))

    assert moved["steps"][0]["step"] == f"{STEP_ID}@{new_blob}"
    assert pins_moved(text_file, versions) == text_file


def test_each_layer_pins_what_is_current_once_it_and_the_layers_before_it_are_loaded(
    tmp_path: Path,
) -> None:
    """Spec: `prepared/` may replace a starter item; the starter keeps pinning its own version,
    the prepared layer pins the replacement (seed/annual-reports/README.md)."""
    starter_step = _write(tmp_path / "items/steps/note.json", _step_file("Note"))
    prepared_step = _write(tmp_path / "prepared/steps/note.json", _step_file("Note it better"))
    for layer in ("items", "prepared"):
        workflow = serialise_definition(ItemId.generate(), _workflow(STALE), LIMITS)
        _write(tmp_path / layer / "workflows/note.json", workflow)

    repin_seed(tmp_path)

    assert _pinned_step(tmp_path / "items/workflows/note.json") == (
        f"{STEP_ID}@{git_blob_id(starter_step)}"
    )
    assert _pinned_step(tmp_path / "prepared/workflows/note.json") == (
        f"{STEP_ID}@{git_blob_id(prepared_step)}"
    )
    assert seed_problems(tmp_path) == []


def test_a_pin_follows_the_item_id_the_server_reads_not_one_quoted_inside(tmp_path: Path) -> None:
    """Spec: a pin names the item ID the definition declares (K2); a text inside it that quotes
    another item's ID does not make the file that item."""
    quoted = f"item_id: {ItemId.generate()}"
    note = serialise_definition(STEP_ID, note_step("Note", "text", quoted), LIMITS)
    step = _write(tmp_path / "items/steps/note.json", note)
    workflow = serialise_definition(ItemId.generate(), _workflow(STALE), LIMITS)
    _write(tmp_path / "items/workflows/note.json", workflow)

    repin_seed(tmp_path)

    assert _pinned_step(tmp_path / "items/workflows/note.json") == (
        f"{STEP_ID}@{git_blob_id(step)}"
    )


def test_a_missing_generated_artifact_is_made_again_from_its_source(tmp_path: Path) -> None:
    """Spec: a generated artifact and its converter's file are one set (seed/library/README.md),
    so the command writes the artifact whole, also where it is missing."""
    _write(tmp_path / "rules.json", b'{"headings": [1, 2]}')
    _write(
        tmp_path / "repin.toml",
        b'[[generated]]\nartifact = "items/artifacts/rules.json"\ncontent_from = "rules.json"\n'
        + f'item_id = "{ItemId.generate()}"\n'.encode()
        + b'name = "Rules"\nschema = "fictional-rules/1"\ndescription = "Invented rules."\n',
    )

    assert seed_problems(tmp_path) == ["items/artifacts/rules.json"]
    repin_seed(tmp_path)

    written = json.loads((tmp_path / "items/artifacts/rules.json").read_bytes())
    assert written["content"] == {"headings": [1, 2]}
    assert seed_problems(tmp_path) == []


def test_an_upcoming_definition_the_server_cannot_parse_keeps_its_bytes(tmp_path: Path) -> None:
    """Spec: `upcoming/` holds a later wave the server may not parse yet
    (seed/processes/README.md)."""
    unparsed = b'{"format": "dmw-step/9", "item_id": "' + str(STEP_ID).encode() + b'"}'
    _write(tmp_path / "upcoming/steps/later.json", unparsed)

    assert repin_seed(tmp_path) == []
    assert (tmp_path / "upcoming/steps/later.json").read_bytes() == unparsed
