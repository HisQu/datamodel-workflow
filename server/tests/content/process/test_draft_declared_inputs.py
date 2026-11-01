"""Spec (WD-1+3 S4-G1): the editor gives an open required input a Workflow default by
writing the inputs module B says the draft stores, changing only that entry's default. B
keeps each stored input whose step input the draft still has, as stored, and adds each
input reading the draft would expose that none of them fills, so a first default leaves
every other input exposed as before. Pure; fictional content only."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.declarations.workflow_declarations import draft_declared_inputs
from dmw.content.process.flattening import FlatStep, FlatWorkflow
from dmw.content.process.steps import StepContent
from dmw.content.process.workflows import StepStart, WorkflowContent, WorkflowRole
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.declarations.model import WorkflowInputDeclaration

TEXT: Final[dict[str, JsonValue]] = {"type": "http://www.w3.org/2001/XMLSchema#string"}
REFERENCE: Final = VersionRef.parse(f"{ItemId.generate()}@{'c' * 40}")
# A person step that reads a required note nothing gives it.
NOTE_STEP: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Read the note",
            "description": "",
            "instructions": "Read the fictional note.",
            "inputs": {"note": {"accepts": ["text"], "required": True}},
            "response": {"kind": "text"},
        },
    }
).definition


def _flat(*keys: str) -> FlatWorkflow:
    return FlatWorkflow(
        workflow=REFERENCE,
        steps=tuple(
            FlatStep(
                key=key,
                step=REFERENCE,
                definition=NOTE_STEP,
                role=WorkflowRole.MAIN,
                start=StepStart.AUTOMATIC,
                input_bindings=MappingProxyType({}),
                enclosing=(),
            )
            for key in keys
        ),
        exports=MappingProxyType({}),
        sub_workflows=MappingProxyType({}),
        outcome_conditions=None,
    )


def _stored(destination: str, default: JsonValue, name: str | None = None) -> dict[str, JsonValue]:
    return {
        "name": destination.replace(".", "_") if name is None else name,
        "accepts": [TEXT],
        "required": True,
        "default": default,
        "label": "Our note",
        "description": "",
        "destination": destination,
    }


def _inputs(
    flat: FlatWorkflow, stored: list[dict[str, JsonValue]] | None
) -> tuple[WorkflowInputDeclaration, ...]:
    workflow = WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Read notes",
            "description": "",
            "structure": {"kind": "sequence"},
            "steps": [
                {
                    "key": step.key,
                    "step": str(REFERENCE),
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {},
                }
                for step in flat.steps
            ],
            "exports": {},
            "derived_from": None,
            "declared_inputs": stored,
        }
    )
    declarations = {step.key: step_declarations(step.definition, None) for step in flat.steps}
    return draft_declared_inputs(workflow, flat, declarations, None)


def test_a_workflow_that_stores_none_gets_what_reading_it_derives() -> None:
    inputs = _inputs(_flat("first", "second"), None)
    assert [(item.name, item.destination, item.default) for item in inputs] == [
        ("note", "first.note", None),
        ("second_note", "second.note", None),
    ]


def test_a_stored_input_keeps_its_default_and_label_and_an_input_it_misses_is_added() -> None:
    inputs = _inputs(_flat("first", "second"), [_stored("first.note", "A fictional note.")])
    assert [(item.destination, item.default, item.label) for item in inputs] == [
        ("first.note", "A fictional note.", "Our note"),
        ("second.note", None, "Note"),
    ]


def test_a_stored_input_of_a_step_the_draft_no_longer_has_goes() -> None:
    inputs = _inputs(_flat("second"), [_stored("first.note", "A fictional note.")])
    assert [item.destination for item in inputs] == ["second.note"]


def test_an_added_input_gets_a_name_no_stored_one_has() -> None:
    """Sol r1: stored names are any the author chose, so the step-prefixed name of an added
    input may be taken as well; the list a save stores keeps every name distinct."""
    stored = [
        _stored("first.note", "A fictional note.", name="second_note"),
        _stored("third.note", "Another fictional note.", name="second_second_note"),
    ]
    inputs = _inputs(_flat("first", "second", "third"), stored)
    assert [(item.destination, item.name) for item in inputs] == [
        ("first.note", "second_note"),
        ("third.note", "second_second_note"),
        ("second.note", "second_second_note_2"),
    ]
