"""A tool's `change_set` output is a staged revision of a change set its step was given
(workflow-design-proposal.md 0.4, "Draft the questions", G-C1): the change set's ID and the
head the tool read, and item edits in the one edit shape module B owns (`ItemEditBody`). A
tool may declare such an output; a step that has one needs a `change_set` input, and the
output is not proposed: DMW commits it on that change set. A change set is still never given
to a tool as a value. Fictional data only."""

from __future__ import annotations

from types import MappingProxyType, SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

from dmw.content.process.tool_step_checks import tool_step_problems
from dmw.content.process.tools import parse_tool
from dmw.content.public.process import (
    ModelUse,
    ToolInput,
    ToolInterface,
    ToolStepDefinition,
    ValueKind,
    value_problems,
)
from dmw.content.public.project import output_value_problems
from tests.content.process.test_process_item_formats import TOOL_FILE

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.definition_context import DefinitionContext

HEAD: Final = "a" * 40
QUESTION: Final[dict[str, JsonValue]] = {
    "kind": "competency_question",
    "question": "Which fictional petitions name a canon of Sonstwo?",
    "sparql": None,
    "example_answer": None,
    "expected_result": None,
    "tags": [],
}


def _staged(*edits: JsonValue) -> JsonValue:
    return {
        "change_set_id": "0192f0e2-7b1e-7c4d-9b1a-3f5e6d7c8b9a",
        "head": HEAD,
        "edits": list(edits),
    }


def test_a_tool_may_declare_a_change_set_output() -> None:
    tool = parse_tool(
        TOOL_FILE.replace(
            '// [outputs.expanded]\n// kind = "text_units"',
            '// [outputs.consolidated]\n// kind = "change_set"',
        ).encode()
    )

    assert tool.content.interface().outputs == {"consolidated": ValueKind.CHANGE_SET}


def test_a_staged_revision_names_its_change_set_head_and_edits() -> None:
    staged = _staged(
        {"operation": "create", "content": QUESTION},
        {
            "operation": "replace",
            "item_id": "0192f0e2-0000-7c4d-9b1a-3f5e6d7c8b9a",
            "content": QUESTION,
        },
        {
            "operation": "remove",
            "kind": "competency_question",
            "item_id": "0192f0e2-1111-7c4d-9b1a-3f5e6d7c8b9a",
        },
    )

    assert output_value_problems(ValueKind.CHANGE_SET, staged) == ()
    assert output_value_problems(ValueKind.CHANGE_SET, _staged()) == ()
    assert output_value_problems(ValueKind.CHANGE_SET, {"change_set_id": "x", "edits": []})
    assert output_value_problems(
        ValueKind.CHANGE_SET, _staged({"operation": "merge", "item_id": "x"})
    )


def test_a_staged_revision_naming_no_change_set_proposes_one_under_a_title() -> None:
    """Spec: G2: without a change set, the staged edits open a new one, which needs its
    title; a change set is named by its ID and head together, never one alone."""
    create: JsonValue = {"operation": "create", "content": QUESTION}

    assert (
        output_value_problems(ValueKind.CHANGE_SET, {"title": "Fictional", "edits": [create]}) == ()
    )
    assert output_value_problems(ValueKind.CHANGE_SET, {"edits": [create]})
    assert output_value_problems(
        ValueKind.CHANGE_SET, {"head": HEAD, "title": "Fictional", "edits": []}
    )
    named: JsonValue = {
        "change_set_id": "0192f0e2-7b1e-7c4d-9b1a-3f5e6d7c8b9a",
        "head": HEAD,
        "title": "A title only a new one needs",
        "edits": [create],
    }
    assert output_value_problems(ValueKind.CHANGE_SET, named)


def test_a_change_set_is_never_given_to_a_tool_by_value() -> None:
    """Spec: value_kinds.py: change set values are made by DMW itself; a staged revision is
    an output form only."""
    assert value_problems(ValueKind.CHANGE_SET, _staged())


def _step(inputs: dict[str, JsonValue]) -> ToolStepDefinition:
    return ToolStepDefinition.model_validate(
        {
            "kind": "tool",
            "name": "Consolidate the questions",
            "description": "Gives matching candidates their questions' IDs.",
            "tool": "builtin:fictional_consolidate@1",
            "inputs": inputs,
            "input_slots": {name: {"accepts": ["change_set"], "required": True} for name in inputs},
            "parameters": {},
            "propose": None,
            "requirements": [],
            "limits": None,
        }
    )


def _context(accepts: tuple[ValueKind, ...]) -> DefinitionContext:
    interface = ToolInterface(
        inputs=MappingProxyType(
            {"candidates": ToolInput(accepts=accepts, required=True)} if accepts else {}
        ),
        parameters=MappingProxyType({}),
        outputs=MappingProxyType({"consolidated": ValueKind.CHANGE_SET}),
        model_use=ModelUse.NONE,
        limits=None,
    )
    catalogue = SimpleNamespace(builtin_tool=lambda _reference: interface)
    return cast("DefinitionContext", SimpleNamespace(catalogue=catalogue, vocabulary=None))


def test_a_change_set_output_revises_a_change_set_input_and_is_not_proposed() -> None:
    wired: dict[str, JsonValue] = {"candidates": {"source": "input", "input": "candidates"}}

    problems = tool_step_problems(
        _step(wired), "step", _context((ValueKind.CHANGE_SET,)), lambda *_: []
    )
    assert problems == []

    unwired = tool_step_problems(_step({}), "step", _context(()), lambda *_: [])
    assert [problem.message for problem in unwired] == [
        "Output 'consolidated' revises a change set the step is given: the tool needs a "
        "'change_set' input."
    ]
