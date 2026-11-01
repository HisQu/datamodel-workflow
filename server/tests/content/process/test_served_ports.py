"""Spec: F102 CP-04, W-6: the Workflow editor binds the output parts module B serves with a
step version (`StepPortsBody`), so a part B's definition check accepts for a binding must be
served, and one it refuses must not, for a person step of every response kind B knows. A
response kind this table lacks fails it, so a new kind can't go unserved. Pure; fictional
content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from pydantic import TypeAdapter

from dmw.api.routes.content.project_content.project_bodies import StepPortsBody
from dmw.content.process.definition_rules import (
    DefinitionContext,
    ResolvedItem,
    definition_problems,
)
from dmw.content.process.flattening import step_part_kinds
from dmw.content.process.step_responses import HumanResponse
from dmw.content.process.steps import OutputPartName, StepContent
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue

if TYPE_CHECKING:
    from pydantic import JsonValue

ASK: Final = VersionRef(ItemId.parse("0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c9101"), GitObjectId("1" * 40))
TAKE: Final = VersionRef(
    ItemId.parse("0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c9102"), GitObjectId("2" * 40)
)


def _slot(*kinds: str) -> JsonValue:
    return {"accepts": list(kinds), "required": True}


# Each response kind's smallest valid person step: its response, and the inputs it reads.
RESPONSES: Final[dict[str, tuple[JsonValue, dict[str, JsonValue]]]] = {
    "text": ({"kind": "text"}, {}),
    "choice": ({"kind": "choice", "options": [{"key": "yes", "label": "Yes"}]}, {}),
    "review_output": (
        {"kind": "review_output", "input": "draft", "comment": "optional"},
        {"draft": _slot("annotations")},
    ),
    "workspace_file": ({"kind": "workspace_file", "suffixes": [".pdf"]}, {}),
    "review_change_set": (
        {"kind": "review_change_set", "input": "change"},
        {"change": _slot("change_set")},
    ),
    "decide_results": (
        {"kind": "decide_results", "input": "found"},
        {"found": _slot("annotations")},
    ),
    "propose_change": ({"kind": "propose_change"}, {}),
    "release_part": ({"kind": "release_part", "part": "what"}, {}),
    "keep_memory": ({"kind": "keep_memory"}, {}),
    "review_memory": ({"kind": "review_memory", "input": "memory"}, {"memory": _slot("memory")}),
}


def _person(response: JsonValue, inputs: dict[str, JsonValue]) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": "Fictional person step",
                "description": "",
                "instructions": "Answer the fictional request.",
                "inputs": inputs,
                "response": response,
            },
        }
    )


def _bindable(asker: StepContent, part: str) -> bool:
    """B's check accepts binding `part` of the asker to a slot that takes every value kind."""
    steps = {ASK: asker, TAKE: _person({"kind": "text"}, {"any": _slot(*ValueKind)})}
    # What the asker reads comes from the fork point, so only the binding under test can fail.
    forked = {
        slot: {"from_step": "@fork_point", "part": "result"} for slot in asker.definition.slots()
    }
    workflow = WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Fictional",
            "description": "",
            "structure": {"kind": "sequence"},
            "steps": [
                {
                    "key": "ask",
                    "step": str(ASK),
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": forked,
                },
                {
                    "key": "take",
                    "step": str(TAKE),
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {"any": {"from_step": "ask", "part": part}},
                },
            ],
            "exports": {},
            "derived_from": None,
        }
    )
    context = DefinitionContext(
        resolve=lambda reference: ResolvedItem(
            kind=ProjectItemKind.STEP, definition=steps[reference]
        ),
        item_exists=lambda _kind, _item: False,
        catalogue=ThreadsStepCatalogue(),
        maximum_workflow_depth=3,
    )
    return not definition_problems(workflow, "content", context)


def test_the_table_has_every_response_kind_b_knows() -> None:
    known = TypeAdapter(HumanResponse).json_schema()["discriminator"]["mapping"]
    assert set(RESPONSES) == set(known)


@pytest.mark.parametrize("kind", sorted(RESPONSES))
def test_b_serves_exactly_the_parts_its_check_binds(kind: str) -> None:
    asker = _person(*RESPONSES[kind])
    parts = step_part_kinds(asker.definition, lambda _reference: None, ThreadsStepCatalogue())
    served = StepPortsBody.of(asker, parts).outputs or {}
    assert set(served) == {part for part in OutputPartName if _bindable(asker, part)}
