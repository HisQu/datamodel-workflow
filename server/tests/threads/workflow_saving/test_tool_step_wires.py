"""Spec: reviews.md R-8, the wires alone: a tool's output is wired by its own name, a ranking to the
few-shot selector that reads it only from a tool; and a built-in tool that acts on a person's
answer (ADR-0026-D2) is saved only wired to a person's step. Pure; fictional IDs."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import BuiltinToolRef, StepContent, StepStart
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.saved_picks import PickedEntry, PickedKind, WorkflowPick
from dmw.threads.preparation.step_catalogue.answered_inputs import ANSWERED_INPUTS
from dmw.threads.preparation.step_catalogue.catalogue import BUILTIN_TOOLS
from dmw.threads.workflow_saving.planning import input_wires, require_answers
from tests.threads.preparation.test_few_shot_examples import _modelling_step
from tests.threads.process_support import tool_step, use, workflow
from tests.threads.services.thread_actions.test_workflow_switches import _human_step

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

STEP = f"0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a@{'1' * 40}"


def _picked(entry: int, reads: Mapping[str, int], made: str, *, tool: bool) -> PickedEntry:
    return PickedEntry(
        pick=WorkflowPick(entry, None, StepStart.AUTOMATIC),
        kind=PickedKind.STEP_TURN,
        step=STEP,
        step_key="step",
        input_entries=reads,
        produced={entry + 1: made},
        tool=tool,
        parts={} if tool else None,
    )


@pytest.mark.parametrize("maker", ["tool", "person"])
def test_a_ranking_is_wired_to_the_examples_that_read_it_when_a_tool_made_it(maker: str) -> None:
    tool = maker == "tool"
    ranked = tool_step(STEP) if tool else _human_step("Confirm the ranking", {})
    picked = [
        _picked(2, {}, "ranking" if tool else "human_input", tool=tool),
        _picked(5, {"examples": 3}, "turn_finished", tool=False),
    ]

    found = input_wires(picked, [ranked.definition, _modelling_step(STEP).definition])

    assert found == ({}, {"similar": (0, "ranking")} if tool else {})


def _acting(tool: str) -> StepContent:
    """A step of the built-in tool, its answered input read from the slot `answer`."""
    name = ANSWERED_INPUTS[tool]
    kinds = [kind.value for kind in BUILTIN_TOOLS[BuiltinToolRef.parse(tool)].inputs[name].accepts]
    slots: JsonValue = {"answer": {"accepts": list(kinds), "required": True}}
    read: JsonValue = {name: {"source": "input", "input": "answer"}}
    return tool_step(tool, inputs=read, input_slots=slots)


@pytest.mark.parametrize("tool", sorted(ANSWERED_INPUTS))
def test_a_tool_that_acts_on_an_answer_is_wired_to_a_persons_step_or_refused(tool: str) -> None:
    steps = {"person": _human_step("Confirm", {}), "other": tool_step(STEP), "act": _acting(tool)}
    definitions = {key: step.definition for key, step in steps.items()}

    def wired(maker: str | None) -> None:
        wire: JsonValue = {"answer": {"from_step": maker, "part": "result"}} if maker else {}
        uses = [use("person", STEP), use("other", STEP), use("act", STEP, wire)]
        require_answers(workflow(uses), definitions)

    wired("person")
    for maker in (None, "other"):
        with pytest.raises(DmwError) as refused:
            wired(maker)
        assert refused.value.code is ErrorCode.INVALID_VALUE
