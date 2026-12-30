"""Spec: reviews.md R-8, the wires alone: a tool's output is wired by its own name, a ranking to the
few-shot selector that reads it only from a tool; and a built-in tool that acts on a person's
answer (ADR-0026-D2) is saved only wired to a person's step. Pure; fictional IDs."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import StepStart
from dmw.kernel.errors import DmwError
from dmw.threads.domain.saved_picks import PickedEntry, PickedKind, WorkflowPick
from dmw.threads.workflow_saving.planning import input_wires, require_answers
from tests.content.process.test_saved_open_inputs import REFS, TEXT, _person
from tests.threads.preparation.test_few_shot_examples import _modelling_step
from tests.threads.process_support import tool_step, use, workflow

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
    confirms: JsonValue = {"kind": "review_output", "input": "ranking", "comment": "optional"}
    person = _person("Confirm the ranking", {"ranking": REFS}, response=confirms)
    picked = [
        _picked(2, {}, "ranking" if tool else "human_input", tool=tool),
        _picked(5, {"examples": 3}, "turn_finished", tool=False),
    ]

    maker_step = tool_step(STEP) if tool else person
    wires = input_wires(picked, [maker_step.definition, _modelling_step(STEP).definition])
    assert wires == ({}, {"similar": (0, "ranking")} if tool else {})


ACTS_ON: Final = {  # what does nothing without a person's answer, and the input naming it
    "builtin:merge_change_set@1": "change_set",
    "builtin:merge_corpus_import@1": "answer",
    "builtin:publish_ontology_release@1": "documentation",
    "builtin:release_dataset@1": "request",
    "builtin:export_release@1": "request",
    "builtin:propose_upstream_change@1": "change_set",
    "builtin:run_plan_units@1": "plan",
}


@pytest.mark.parametrize("tool", ACTS_ON)
def test_a_tool_that_acts_on_an_answer_is_wired_to_a_persons_step_or_refused(tool: str) -> None:
    read: JsonValue = {ACTS_ON[tool]: {"source": "input", "input": "answer"}}
    acting = tool_step(tool, inputs=read, input_slots={"answer": TEXT})
    steps = {"person": _person("Confirm", {}), "other": tool_step(STEP), "act": acting}
    definitions = {key: step.definition for key, step in steps.items()}

    def wired(maker: str | None) -> None:
        wire: JsonValue = {"answer": {"from_step": maker, "part": "result"}} if maker else {}
        uses = [use("person", STEP), use("other", STEP), use("act", STEP, wire)]
        require_answers(workflow(uses), definitions)

    wired("person")
    for maker in (None, "other"):
        with pytest.raises(DmwError, match="acts on a person's answer"):
            wired(maker)
