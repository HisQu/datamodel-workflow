"""The seed's repin reads a definition's pins as the server does (C1-01, K2): from the item's
format, not from a string's shape. A Workflow's pinned step moves to the step's current
version; a text a person typed that looks like that version stays text. Fictional content
only."""

from __future__ import annotations

import importlib.util
import json
import sys
from typing import TYPE_CHECKING, Final

from dmw.content.process.definition_files import serialise_definition
from dmw.content.process.workflows import WorkflowContent
from dmw.kernel.ids import ItemId
from tests.content.fictional_definitions import note_step
from tests.seed.seed_files import SEED_DIRECTORY

if TYPE_CHECKING:
    from types import ModuleType

STEP_ID: Final = ItemId.parse("019a1111-0000-7000-8000-0000000000a1")
OLD: Final = f"{STEP_ID}@{'1' * 40}"
NEW_BLOB: Final = "2" * 40


def _repin() -> ModuleType:
    specification = importlib.util.spec_from_file_location(
        "processes_repin_reading", SEED_DIRECTORY / "repin.py"
    )
    assert specification is not None
    assert specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    sys.modules[specification.name] = module
    specification.loader.exec_module(module)
    return module


def test_the_seed_repin_moves_a_pin_but_not_text_that_looks_like_one() -> None:
    """Spec: C1-01, K2; ADR-0032 D8: a Workflow's `step` is a pin and moves to the step's current
    version; a text default typed as that version is no pin and keeps its bytes."""
    repin = _repin()
    workflow = WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Note it",
            "description": "Runs the note step.",
            "structure": {"kind": "sequence"},
            "steps": [
                {
                    "key": "note",
                    "step": OLD,
                    "role": "main",
                    "start": "on_request",
                    "input_bindings": {},
                }
            ],
            "exports": {},
            "derived_from": None,
        }
    )
    versions = {str(STEP_ID): NEW_BLOB}
    workflow_file = serialise_definition(ItemId.generate(), workflow, repin.LIMITS)
    note = note_step("Note the version", "text", OLD)
    text_file = serialise_definition(ItemId.generate(), note, repin.LIMITS)

    moved = json.loads(repin.repinned(workflow_file, versions))
    kept = repin.repinned(text_file, versions)

    assert moved["steps"][0]["step"] == f"{STEP_ID}@{NEW_BLOB}"
    assert kept == text_file
