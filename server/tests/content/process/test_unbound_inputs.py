"""Spec: a Workflow binds each required input of its steps, exposes it as its own input, or
leaves it to a default (WD-1+3 D-7). B's definition check says "not bound" only where the
planner would find no value either: a default of the step's own declaration fills the input
as it does for the planner (`default_of`), and a declared Workflow input fills it at the start.
Pure; fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.definition_rules import (
    DefinitionContext,
    ResolvedItem,
    definition_problems,
)
from dmw.content.process.steps import StepContent
from dmw.content.process.workflow_rules import InputFill, slot_fills
from dmw.content.process.workflows import StepUse, WorkflowContent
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


RANKED: Final = VersionRef(
    item_id=ItemId.parse("0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c9003"), version=GitObjectId("3" * 40)
)
STEPS[RANKED] = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "agent",
            "name": "Model like the examples",
            "description": "",
            "prompt": f"{ItemId.parse('0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c9004')}@{'4' * 40}",
            "placeholders": {
                "examples": {
                    "source": "selector",
                    "selector": {
                        "kind": "few_shot_examples",
                        "version": 1,
                        "examples": {"source": "ranking", "input": "similar"},
                        "maximum_examples": 3,
                        "include_notes": True,
                    },
                }
            },
            "inputs": {"similar": {"accepts": ["item_refs"], "required": True}},
            "skills": [],
            "tools": {"dmw": [], "item_tools": [], "skill_servers": []},
            "output": {"kind": "text"},
            "session": {"mode": "isolated"},
            "context_compaction": {"method": "none", "version": 1, "parameters": {}},
            "requirements": [{"capability": "text", "equals": True}],
            "limits": None,
            "declared_inputs": [
                {
                    "name": "similar",
                    "accepts": [
                        {"type": "https://w3id.org/hisqu/dmw/process#RankedReference", "many": True}
                    ],
                    "required": True,
                    "default": [],
                    "label": "Similar examples",
                    "description": "",
                }
            ],
        },
    }
)


@pytest.mark.parametrize(
    ("step", "bound_to", "exposed", "fill"),
    [
        (NOTED, "earlier", (), InputFill.STEP_OUTPUT),
        (NOTED, "@fork_point", (), InputFill.FORK_POINT),
        (NOTED, None, ("read.note",), InputFill.WORKFLOW_INPUT),
        (DEFAULTED, None, (), InputFill.DEFAULT),
        (NOTED, None, (), InputFill.MISSING),
        (RANKED, None, (), InputFill.MISSING),
    ],
)
def test_the_editor_is_served_what_fills_each_slot(
    step: VersionRef, bound_to: str | None, exposed: tuple[str, ...], fill: InputFill
) -> None:
    """Spec: F102 CP-04: what fills a slot is B's to say, by the rule its "not bound"
    problem uses, so an editor shows a slot a binding, the fork point, a Workflow input or a
    default fills as filled."""
    slot = "similar" if step == RANKED else "note"
    bindings = {} if bound_to is None else {slot: {"from_step": bound_to, "part": "result"}}
    use = StepUse.model_validate(
        {
            "key": "read",
            "step": str(step),
            "role": "main",
            "start": "automatic",
            "input_bindings": bindings,
        }
    )
    assert slot_fills(use, STEPS[step].definition, frozenset(exposed)) == {slot: fill}


def test_a_default_fills_no_slot_only_a_ranking_reads() -> None:
    """Sol S4a-1 S1: such a slot takes an entry, never a value, so the planner applies no
    default to it; the check doesn't count one either."""
    assert "Required input 'similar' is not bound." in _problems(RANKED)
