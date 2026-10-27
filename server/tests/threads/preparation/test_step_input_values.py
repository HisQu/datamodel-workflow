"""Input values on a step run (ADR-0032 D7; built provisionally, awaiting acceptance): they
are checked against the step's declared inputs, fill the slot a placeholder reads, and are
frozen with the turn, left out when there are none. Fictional content only."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final, cast

from dmw.content.public.process import (
    AgentStepDefinition,
    DisabledCode,
    step_declarations,
    step_value_problems,
)
from dmw.kernel.ids import ItemId, TurnId
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.preparation.turn_builder import TurnPlan
from dmw.threads.preparation.turn_inputs import InputContext, input_text
from dmw.threads.protocol.turns import TurnKind
from tests.content.fictional_definitions import annotation_step, proposal_step
from tests.threads.log_builder import LogBuilder

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads.domain.path_types import PathView
    from dmw.threads.preparation.turn_builder import SessionChooser

PROMPT: Final = f"{ItemId.generate()}@{'b' * 40}"
PROPOSE: Final = cast("AgentStepDefinition", proposal_step(PROMPT).definition)


def _problems(
    values: dict[str, JsonValue], filled: frozenset[str] = frozenset({"annotations"})
) -> list[tuple[DisabledCode, str | None]]:
    inputs = step_declarations(PROPOSE, None).inputs
    return [
        (problem.code, problem.input)
        for problem in step_value_problems(PROPOSE, inputs, values, filled)
    ]


def test_values_are_checked_against_the_declared_inputs() -> None:
    assert _problems({"feedback": "Fewer classes, please."}) == []
    assert _problems({"feedback": 3}) == [(DisabledCode.INVALID_VALUE, "feedback")]
    assert _problems({"colour": "blue"}) == [(DisabledCode.UNKNOWN_INPUT, "colour")]
    assert _problems({}, filled=frozenset()) == [(DisabledCode.MISSING_INPUT, "annotations")]

    annotate = annotation_step(PROMPT, str(ItemId.generate())).definition
    inputs = step_declarations(annotate, None).inputs
    (problem,) = step_value_problems(annotate, inputs, {"subject": "a document"}, frozenset())
    assert (problem.code, problem.input) == (DisabledCode.NOT_A_VALUE_INPUT, "subject")


def test_a_value_fills_the_slot_a_placeholder_reads() -> None:
    async def no_session(*_: object) -> object:
        raise AssertionError

    plan = TurnPlan(
        turn_id=str(TurnId.generate()),
        turn_kind=TurnKind.STEP,
        step_key=None,
        step=None,
        covers=(),
        input_entries={},
        requested_by=None,
        choose_session=cast("SessionChooser", no_session),
        input_values=MappingProxyType({"feedback": "Fewer classes.", "annotations": [{"a": 1}]}),
    )
    context = InputContext(view=cast("PathView", None), outline=None, path=(), plan=plan)
    assert input_text(context, slot="feedback", required=False) == ("Fewer classes.", None)
    text, entry = input_text(context, slot="annotations", required=True)
    assert entry is None
    assert '"a": 1' in text


def test_values_are_frozen_with_the_turn_and_left_out_when_there_are_none() -> None:
    log = LogBuilder().started(workflow=False)
    log.requested(TurnId.generate(), step_key="propose")
    payload = log.entries[-1].payload
    assert isinstance(payload, TurnRequestedPayload)
    assert "input_values" not in payload.model_dump(mode="json")

    valued = payload.model_copy(update={"input_values": {"feedback": "Fewer classes."}})
    dumped = valued.model_dump(mode="json")
    assert dumped["input_values"] == {"feedback": "Fewer classes."}
    assert TurnRequestedPayload.model_validate(dumped) == valued
