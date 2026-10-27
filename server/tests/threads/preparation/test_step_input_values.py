"""Input values on a step run (ADR-0032 D7; built provisionally, awaiting acceptance): they
are checked against the step's declared inputs, fill the slot a placeholder reads, and are
frozen with the turn, left out when there are none. Fictional content only."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final, cast

from dmw.content.public.process import (
    AgentStepDefinition,
    DisabledCode,
    ValueSource,
    step_declarations,
    step_values,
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
    fitted = step_values(PROPOSE, inputs, values, filled_otherwise=filled, workflow_defaults={})
    return [(problem.code, problem.input) for problem in fitted.problems]


def test_values_are_checked_against_the_declared_inputs() -> None:
    assert _problems({"feedback": "Fewer classes, please."}) == []
    assert _problems({"feedback": 3}) == [(DisabledCode.INVALID_VALUE, "feedback")]
    assert _problems({"colour": "blue"}) == [(DisabledCode.UNKNOWN_INPUT, "colour")]
    assert _problems({}, filled=frozenset()) == [(DisabledCode.MISSING_INPUT, "annotations")]

    annotate = annotation_step(PROMPT, str(ItemId.generate())).definition
    inputs = step_declarations(annotate, None).inputs
    (problem,) = step_values(
        annotate,
        inputs,
        {"subject": "a document"},
        filled_otherwise=frozenset(),
        workflow_defaults={},
    ).problems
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


def test_a_slot_without_a_value_takes_the_workflows_default_then_the_steps() -> None:
    declared = [
        declaration.model_copy(update={"default": "Use this default"})
        if declaration.name == "feedback"
        else declaration
        for declaration in step_declarations(PROPOSE, None).inputs
    ]
    step = PROPOSE.model_copy(update={"declared_inputs": tuple(declared)})
    inputs = step_declarations(step, None).inputs

    def fitted(values: dict[str, JsonValue], defaults: dict[str, JsonValue]) -> object:
        result = step_values(
            step,
            inputs,
            values,
            filled_otherwise=frozenset({"annotations"}),
            workflow_defaults=defaults,
        )
        assert result.problems == ()
        return dict(result.values)

    assert fitted({}, {}) == {"feedback": "Use this default"}
    assert fitted({}, {"feedback": "The Workflow's"}) == {"feedback": "The Workflow's"}
    assert fitted({"feedback": "This run's"}, {"feedback": "The Workflow's"}) == {
        "feedback": "This run's"
    }


def test_a_default_that_does_not_fit_is_refused_naming_its_source() -> None:
    declared = [
        declaration.model_copy(update={"default": 3})
        if declaration.name == "feedback"
        else declaration
        for declaration in step_declarations(PROPOSE, None).inputs
    ]
    step = PROPOSE.model_copy(update={"declared_inputs": tuple(declared)})
    inputs = step_declarations(step, None).inputs
    for values, defaults, source in (
        ({}, {}, ValueSource.STEP_DEFAULT),
        ({}, {"feedback": 3}, ValueSource.WORKFLOW_DEFAULT),
        ({"feedback": 3}, {}, ValueSource.RUN_VALUE),
    ):
        (problem,) = step_values(
            step,
            inputs,
            values,
            filled_otherwise=frozenset({"annotations"}),
            workflow_defaults=defaults,
        ).problems
        assert (problem.code, problem.input, problem.source) == (
            DisabledCode.INVALID_VALUE,
            "feedback",
            source,
        )
