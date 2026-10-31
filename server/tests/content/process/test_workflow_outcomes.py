"""Spec: a Workflow declares what a run must show to have done what it promises (W-22,
`outcome_conditions`): each condition names one of its own steps and a part of the kind it
tests, a check report, a change set, or a person step's choice among its options. A Workflow
that declares none keeps its file as it was."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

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


def _reference(number: int) -> VersionRef:
    return VersionRef(
        item_id=ItemId.parse(f"0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c9{number:03x}"),
        version=GitObjectId(f"{number:040x}"),
    )


def _human(response: JsonValue) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": "Decide",
                "description": "",
                "instructions": "Decide on the fictional change.",
                "inputs": {},
                "response": response,
            },
        }
    )


CHECK: Final = _reference(1)
TRIAGE: Final = _reference(2)
NOTE: Final = _reference(3)
STEPS: Final = {
    CHECK: StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "tool",
                "name": "Run the checks",
                "description": "",
                "tool": "builtin:run_checks@1",
                "inputs": {},
                "input_slots": {},
                "parameters": {},
                "propose": None,
                "requirements": [],
                "limits": None,
            },
        }
    ),
    TRIAGE: _human(
        {
            "kind": "choice",
            "options": [{"key": "keep", "label": "Keep"}, {"key": "skip", "label": "Skip"}],
        }
    ),
    NOTE: _human({"kind": "text"}),
}


def _context() -> DefinitionContext:
    def resolve(reference: VersionRef) -> ResolvedItem | None:
        found = STEPS.get(reference)
        return ResolvedItem(kind=ProjectItemKind.STEP, definition=found) if found else None

    return DefinitionContext(
        resolve=resolve,
        item_exists=lambda _kind, _item: False,
        catalogue=ThreadsStepCatalogue(),
        maximum_workflow_depth=3,
    )


def _workflow(*conditions: JsonValue) -> dict[str, JsonValue]:
    workflow: dict[str, JsonValue] = {
        "kind": "workflow",
        "name": "Fictional",
        "description": "",
        "structure": {"kind": "sequence"},
        "steps": [
            {
                "key": key,
                "step": str(step),
                "role": "main",
                "start": "automatic",
                "input_bindings": {},
            }
            for key, step in (("check", CHECK), ("triage", TRIAGE), ("note", NOTE))
        ],
        "exports": {},
        "derived_from": None,
    }
    if conditions:
        workflow["outcome_conditions"] = list(conditions)
    return workflow


def _problems(*conditions: JsonValue) -> dict[str, str]:
    content = WorkflowContent.model_validate(_workflow(*conditions))
    return {
        problem.path: problem.message
        for problem in definition_problems(content, "content", _context())
    }


def test_a_workflow_that_declares_no_outcome_keeps_its_file_as_it_was() -> None:
    content = WorkflowContent.model_validate(_workflow())

    assert content.outcome_conditions is None
    assert "outcome_conditions" not in content.model_dump(mode="json")


def test_each_condition_reads_a_part_of_the_kind_it_tests() -> None:
    assert (
        _problems(
            {"kind": "check_passes", "step": "check", "part": "report"},
            {"kind": "choice_made", "step": "triage", "choice": "keep"},
        )
        == {}
    )
    assert set(
        _problems(
            {"kind": "check_passes", "step": "check", "part": "result"},
            {"kind": "change_set_merged", "step": "check", "part": "report"},
            {"kind": "choice_made", "step": "note", "choice": "keep"},
            {"kind": "choice_made", "step": "triage", "choice": "maybe"},
        )
    ) == {
        "content.outcome_conditions.0.part",
        "content.outcome_conditions.1.part",
        "content.outcome_conditions.2",
        "content.outcome_conditions.3.choice",
    }


def test_a_condition_names_one_of_the_workflows_own_steps() -> None:
    with pytest.raises(ValidationError, match="which is no step"):
        WorkflowContent.model_validate(
            _workflow({"kind": "check_passes", "step": "elsewhere", "part": "report"})
        )
