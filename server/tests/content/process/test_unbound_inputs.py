"""Spec: a Workflow binds each required input of its steps, exposes it as its own input, or
leaves it to a default (WD-1+3 D-7). B's definition check says "not bound" only where the
planner would find no value either: a default of the step's own declaration fills the input
as it does for the planner (`default_of`), and a declared Workflow input fills it at the start.
Pure; fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.definition_rules import (
    DefinitionContext,
    ResolvedItem,
    definition_problems,
)
from dmw.content.process.steps import StepContent
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue

if TYPE_CHECKING:
    from pydantic import JsonValue

TEXT: Final[dict[str, JsonValue]] = {"type": "http://www.w3.org/2001/XMLSchema#string"}
NOTED: Final = VersionRef(
    item_id=ItemId.parse("0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c9001"), version=GitObjectId("1" * 40)
)
DEFAULTED: Final = VersionRef(
    item_id=ItemId.parse("0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c9002"), version=GitObjectId("2" * 40)
)


def _step(default: JsonValue) -> StepContent:
    """A person step that reads a required note, declared with `default`."""
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": "Read the note",
                "description": "",
                "instructions": "Read the fictional note.",
                "inputs": {"note": {"accepts": ["text"], "required": True}},
                "response": {"kind": "text"},
                "declared_inputs": [
                    {
                        "name": "note",
                        "accepts": [TEXT],
                        "required": True,
                        "default": default,
                        "label": "Note",
                        "description": "",
                    }
                ],
            },
        }
    )


STEPS: Final = {NOTED: _step(None), DEFAULTED: _step("A fictional note.")}


def _problems(step: VersionRef, **workflow: JsonValue) -> list[str]:
    def resolve(reference: VersionRef) -> ResolvedItem | None:
        found = STEPS.get(reference)
        return ResolvedItem(kind=ProjectItemKind.STEP, definition=found) if found else None

    content = WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Fictional",
            "description": "",
            "structure": {"kind": "sequence"},
            "steps": [
                {
                    "key": "read",
                    "step": str(step),
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {},
                }
            ],
            "exports": {},
            "derived_from": None,
            **workflow,
        }
    )
    context = DefinitionContext(
        resolve=resolve,
        item_exists=lambda _kind, _item: False,
        catalogue=ThreadsStepCatalogue(),
        maximum_workflow_depth=3,
    )
    return [problem.message for problem in definition_problems(content, "content", context)]


def test_a_required_input_nothing_binds_or_fills_is_not_bound() -> None:
    assert "Required input 'note' is not bound." in _problems(NOTED)


def test_a_default_of_the_steps_own_declaration_fills_it() -> None:
    assert "Required input 'note' is not bound." not in _problems(DEFAULTED)


def test_a_declared_workflow_input_fills_it_at_the_start() -> None:
    exposed: JsonValue = [
        {
            "name": "note",
            "accepts": [TEXT],
            "required": True,
            "default": None,
            "label": "Note",
            "description": "",
            "destination": "read.note",
        }
    ]
    assert "Required input 'note' is not bound." not in _problems(NOTED, declared_inputs=exposed)
