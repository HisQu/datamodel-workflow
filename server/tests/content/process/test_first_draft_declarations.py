"""`dmw-workflow/2` and `dmw-step/2` files stored with ADR-0032's first-draft declarations
(data `kinds`) read as today's type references, their bytes unchanged
(`declarations/first_draft.py`). Fictional content only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_model import item_class
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.first_draft import declarations_of_first_draft
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind

HISTORY: Final = Path(__file__).parents[3] / "seed" / "library" / "history" / "16-5b5ace588859.json"
KEEP_A_MEMORY: Final = "01a17d13-e68d-74dd-9105-661253d469cb"


def test_a_stored_first_draft_workflow_reads_with_type_references() -> None:
    """The library's history keeps "Keep a memory" as it was merged on 27 Oct."""
    history = json.loads(HISTORY.read_bytes())
    (stored,) = [
        item["file"]
        for change_set in history["change_sets"]
        for item in change_set["items"]
        if item["item_id"] == KEEP_A_MEMORY
    ]
    assert '"kinds"' in stored, "the history file keeps the first draft's bytes"

    content = parse_definition(stored.encode()).content

    assert isinstance(content, WorkflowContent)
    text = TypeRef.of_base(BaseType.STRING)
    assert [(item.name, item.accepts) for item in content.declared_inputs or ()] == [
        ("passages", (text,)),
        ("origin", (text,)),
    ]


def test_first_draft_kinds_map_to_the_types_the_runtime_holds() -> None:
    fields = declarations_of_first_draft(
        {
            "declared_inputs": [
                {"name": "subject", "kinds": ["document", "segment"], "segment_type": "page"},
                {"name": "step", "kinds": ["item"], "item_kind": "step"},
                {"name": "notes", "kinds": ["annotations"], "accepts_nothing_else": True},
            ],
            "declared_outputs": [{"name": "result", "kind": "change_set", "item_kinds": ["step"]}],
        }
    )

    step_class = item_class(ProjectItemKind.STEP)
    assert fields == {
        "declared_inputs": [
            {
                "name": "subject",
                "accepts": [
                    {"type": BaseType.DOCUMENT.value},
                    {"type": BaseType.SEGMENT.value, "segment_type": "page"},
                ],
            },
            {"name": "step", "accepts": [{"type": step_class}]},
            {
                "name": "notes",
                "accepts_nothing_else": True,
                "accepts": [{"type": BaseType.ANNOTATION.value, "many": True}],
            },
        ],
        "declared_outputs": [
            {
                "name": "result",
                "produces": [{"type": BaseType.CHANGE_SET.value, "holds": [step_class]}],
            }
        ],
    }
