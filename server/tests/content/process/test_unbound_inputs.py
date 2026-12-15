"""Spec: a Workflow binds each required input of its steps, exposes it as its own input, or
leaves it to a default (WD-1+3 D-7). B's definition check says "not bound" only where the
planner would find no value either: a default of the step's own declaration fills the input
as it does for the planner (`default_of`), and a declared Workflow input fills it at the start.
The Workflow editor shows and binds what B serves of these rules (F102 CP-04). Pure; fictional
content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from pydantic import TypeAdapter

from dmw.api.routes.content.project_content.project_bodies import StepPortsBody
from dmw.api.routes.process_authoring.bodies import DefinitionValidationResultBody
from dmw.content.process.definition_rules import (
    DefinitionContext,
    DefinitionProblem,
    ResolvedItem,
    definition_problems,
)
from dmw.content.process.flattening import step_part_kinds
from dmw.content.process.step_responses import HumanResponse
from dmw.content.process.steps import OutputPartName, StepContent
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.workflow_rules import InputFill, slot_fills
from dmw.content.process.workflows import StepUse, WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue

if TYPE_CHECKING:
    from collections.abc import Mapping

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


def _problems(
    step: VersionRef, resolved: Mapping[VersionRef, StepContent] = STEPS, **workflow: JsonValue
) -> list[str]:
    return [problem.message for problem in _found(step, resolved, **workflow)]


def _found(
    step: VersionRef, resolved: Mapping[VersionRef, StepContent] = STEPS, **workflow: JsonValue
) -> list[DefinitionProblem]:
    def resolve(reference: VersionRef) -> ResolvedItem | None:
        found = resolved.get(reference)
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
    return definition_problems(content, "content", context)


@pytest.mark.parametrize(
    ("step", "workflow", "bound"),
    [
        (NOTED, {}, False),
        (DEFAULTED, {}, True),  # a default of the step's own declaration fills it
        (
            NOTED,
            {
                "declared_inputs": [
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
            },
            True,  # a declared Workflow input fills it at the start
        ),
    ],
    ids=["nothing fills it", "its default", "a declared Workflow input"],
)
def test_a_required_input_nothing_binds_or_fills_is_not_bound(
    step: VersionRef, workflow: dict[str, JsonValue], *, bound: bool
) -> None:
    assert (
        "Required input 'note' is not bound." in _problems(step, STEPS, **workflow)
    ) is not bound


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
    ],
)
def test_the_editor_is_served_what_fills_each_slot(
    step: VersionRef, bound_to: str | None, exposed: tuple[str, ...], fill: InputFill
) -> None:
    """Spec: F102 CP-04: what fills a slot is B's to say, by the rule its "not bound"
    problem uses, so an editor shows a slot a binding, the fork point, a Workflow input or a
    default fills as filled."""
    bound = {} if bound_to is None else {"note": {"from_step": bound_to, "part": "result"}}
    placed = {"key": "read", "step": str(step), "role": "main", "start": "automatic"}
    use = StepUse.model_validate({**placed, "input_bindings": bound})
    assert slot_fills(use, STEPS[step].definition, frozenset(exposed)) == {"note": fill}


def test_a_default_fills_no_slot_only_a_ranking_reads() -> None:
    """Sol S4a-1 S1: such a slot takes an entry, never a value, so the planner applies no
    default to it; the check doesn't count one either."""
    assert "Required input 'similar' is not bound." in _problems(RANKED)


ASK: Final = VersionRef.parse(f"0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c9101@{'5' * 40}")
TAKE: Final = VersionRef.parse(f"0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c9102@{'6' * 40}")
# Each response kind: what its response holds besides its kind, and the kind its input reads.
RESPONSES: Final[dict[str, tuple[dict[str, JsonValue], str | None]]] = {
    "text": ({}, None),
    "choice": ({"options": [{"key": "yes", "label": "Yes"}]}, None),
    "review_output": ({"input": "read", "comment": "optional"}, "annotations"),
    "workspace_file": ({"suffixes": [".pdf"]}, None),
    "review_change_set": ({"input": "read"}, "change_set"),
    "decide_results": ({"input": "read"}, "annotations"),
    "propose_change": ({}, None),
    "release_part": ({"part": "what"}, None),
    "keep_memory": ({}, None),
    "review_memory": ({"input": "read"}, "memory"),
}


def _person(response: JsonValue, inputs: dict[str, JsonValue]) -> StepContent:
    definition = {"kind": "human", "name": "Ask", "description": "", "instructions": "Do."}
    return StepContent.model_validate(
        {"kind": "step", "definition": {**definition, "inputs": inputs, "response": response}}
    )


def _bindable(asker: StepContent, part: str) -> bool:
    """B's check accepts `take` binding `part` of `ask`, with a slot that takes every kind;
    what `ask` reads comes from the fork point, so only the binding under test can fail."""
    taker = _person({"kind": "text"}, {"any": {"accepts": list(ValueKind), "required": True}})
    slots = asker.definition.slots()
    forked: JsonValue = {slot: {"from_step": "@fork_point", "part": "result"} for slot in slots}
    taken: JsonValue = {"any": {"from_step": "ask", "part": part}}
    uses = [("ask", ASK, forked), ("take", TAKE, taken)]
    steps: JsonValue = [
        {"key": key, "step": str(at), "role": "main", "start": "automatic", "input_bindings": bound}
        for key, at, bound in uses
    ]
    return not _problems(ASK, {ASK: asker, TAKE: taker}, steps=steps)


@pytest.mark.parametrize(
    "kind", sorted(TypeAdapter(HumanResponse).json_schema()["discriminator"]["mapping"])
)
def test_b_serves_exactly_the_parts_its_check_binds(kind: str) -> None:
    """Spec: F102 CP-04, W-6: the editor binds the parts B serves with a step version, so B
    serves a part exactly when its check binds it, for every response kind B knows; a kind
    this table lacks fails, so a new kind can't go unserved."""
    held, reads = RESPONSES[kind]
    inputs: dict[str, JsonValue] = {"read": {"accepts": [reads], "required": True}} if reads else {}
    asker = _person({"kind": kind, **held}, inputs)
    parts = step_part_kinds(asker.definition, lambda _reference: None, ThreadsStepCatalogue())
    served = StepPortsBody.of(asker, parts).outputs or {}
    assert set(served) == {part for part in OutputPartName if _bindable(asker, part)}


def test_a_required_input_not_bound_says_its_code_and_input() -> None:
    """The hand-over of 14 Dec, number 2: a new author's editor says "not bound" in the reader's
    language, so the problem names its rule and the input, besides B's English sentence."""
    problem = DefinitionValidationResultBody.of(_found(NOTED)).problems[0]
    assert (problem.rule, problem.values) == ("input_unbound", {"input": "note"})
