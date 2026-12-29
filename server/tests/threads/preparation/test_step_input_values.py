"""Input values on a step run (ADR-0032 D7): they
are checked against the step's declared inputs, fill the slot a placeholder reads, and are
frozen with the turn, left out when there are none. Fictional content only."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final, cast

from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.declarations.fitting import workflow_defaults_by_destination
from dmw.content.process.declarations.workflow_declarations import workflow_declarations
from dmw.content.process.declarations.workflow_readiness import readiness
from dmw.content.process.flattening import flatten_workflow
from dmw.content.public.process import (
    AgentStepDefinition,
    DisabledCode,
    SubWorkflowUse,
    ValueSource,
    WorkflowContent,
    WorkflowInputDeclaration,
    WorkflowRole,
    step_declarations,
    step_values,
    workflow_defaults_at,
)
from dmw.kernel.ids import ItemId, ProjectId, TurnId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.preparation.turn_builder import TurnPlan
from dmw.threads.preparation.turn_inputs import InputContext, input_text
from dmw.threads.protocol.turns import TurnKind
from tests.content.fictional_definitions import annotation_step, proposal_step
from tests.threads.log_builder import LogBuilder
from tests.threads.process_support import use, workflow

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.flattening import DefinitionReader
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.preparation.turn_builder import SessionChooser

PROMPT: Final = f"{ItemId.generate()}@{'b' * 40}"
PROPOSE: Final = cast("AgentStepDefinition", proposal_step(PROMPT).definition)
TYPES: Final = core_types()


def _problems(
    values: dict[str, JsonValue], filled: frozenset[str] = frozenset({"annotations"})
) -> list[tuple[DisabledCode, str | None]]:
    inputs = step_declarations(PROPOSE, None).inputs
    fitted = step_values(PROPOSE, inputs, values, entries=filled, workflow_defaults={}, types=TYPES)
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
        entries=frozenset(),
        workflow_defaults={},
        types=TYPES,
    ).problems
    assert (problem.code, problem.input) == (DisabledCode.NOT_A_VALUE_INPUT, "subject")


def test_a_value_fills_the_slot_a_placeholder_reads() -> None:
    async def no_session(*_: object) -> object:
        raise AssertionError

    plan = TurnPlan(
        turn_id=str(TurnId.generate()),
        project_id=ProjectId.generate(),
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
            entries=frozenset({"annotations"}),
            workflow_defaults=defaults,
            types=TYPES,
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
            entries=frozenset({"annotations"}),
            workflow_defaults=defaults,
            types=TYPES,
        ).problems
        assert (problem.code, problem.input, problem.source) == (
            DisabledCode.INVALID_VALUE,
            "feedback",
            source,
        )


def _nested_child() -> tuple[dict[VersionRef, object], VersionRef]:
    """A child Workflow whose stored input gives `propose.feedback` a default, and a
    parent that nests it as `nested`."""
    step_ref = VersionRef(item_id=ItemId.generate(), version=GitObjectId("c" * 40))
    child_ref = VersionRef(item_id=ItemId.generate(), version=GitObjectId("d" * 40))
    parent_ref = VersionRef(item_id=ItemId.generate(), version=GitObjectId("e" * 40))
    default = {
        "name": "feedback",
        "accepts": [{"type": "http://www.w3.org/2001/XMLSchema#string"}],
        "required": False,
        "default": "Child default",
        "label": "Feedback",
        "description": "",
        "destination": "propose.feedback",
    }
    child = workflow([use("propose", str(step_ref))]).model_copy(
        update={"declared_inputs": (WorkflowInputDeclaration.model_validate(default),)}
    )
    parent = WorkflowContent.model_validate(
        {
            **workflow([use("propose", str(step_ref))]).model_dump(mode="json", exclude={"steps"}),
            "steps": [{"key": "nested", "workflow": str(child_ref), "role": "main"}],
        }
    )
    contents: dict[VersionRef, object] = {
        step_ref: proposal_step(PROMPT),
        child_ref: child,
        parent_ref: parent,
    }
    return contents, parent_ref


def test_a_sub_workflows_default_reaches_its_step_when_nested() -> None:
    contents, parent_ref = _nested_child()
    child_ref = next(
        ref
        for ref, item in contents.items()
        if isinstance(item, WorkflowContent) and ref != parent_ref
    )
    read = cast("DefinitionReader", contents.get)
    for root, key in ((child_ref, "propose"), (parent_ref, "nested.propose")):
        flat = flatten_workflow(root, read, maximum_depth=3)
        assert dict(workflow_defaults_at(flat, key, read)) == {"feedback": "Child default"}


def test_prepare_and_a_run_give_a_twice_nested_childs_default_alike() -> None:
    """Root → middle → child: the child gives `feedback` a default; the middle exposes
    that destination as required, with no default of its own."""
    contents, nesting_ref = _nested_child()
    child_ref = next(
        ref
        for ref, item in contents.items()
        if isinstance(item, WorkflowContent) and ref != nesting_ref
    )
    nesting = cast("WorkflowContent", contents[nesting_ref])
    exposed = {
        "name": "feedback",
        "accepts": [{"type": "http://www.w3.org/2001/XMLSchema#string"}],
        "required": True,
        "label": "Feedback",
        "description": "",
        "destination": "inner.propose.feedback",
    }
    middle = nesting.model_copy(
        update={
            "steps": (
                SubWorkflowUse(key="inner", workflow=str(child_ref), role=WorkflowRole.MAIN),
            ),
            "declared_inputs": (WorkflowInputDeclaration.model_validate(exposed),),
        }
    )
    middle_ref = VersionRef(item_id=ItemId.generate(), version=GitObjectId("f" * 40))
    root_ref = VersionRef(item_id=ItemId.generate(), version=GitObjectId("a" * 40))
    root = nesting.model_copy(
        update={
            "steps": (
                SubWorkflowUse(key="middle", workflow=str(middle_ref), role=WorkflowRole.MAIN),
            )
        }
    )
    contents |= {middle_ref: middle, root_ref: root}
    read = cast("DefinitionReader", contents.get)
    flat = flatten_workflow(root_ref, read, maximum_depth=4)
    key = "middle.inner.propose"
    steps = {step.key: step_declarations(step.definition, None) for step in flat.steps}
    inputs = workflow_declarations(root, flat, steps, read).inputs
    (feedback,) = [item for item in inputs if item.destination == f"{key}.feedback"]

    prepared = readiness(
        (feedback,), (), {}, {}, workflow_defaults_by_destination(flat, read), types=TYPES
    )
    (step,) = [item for item in flat.steps if item.key == key]
    run = step_values(
        step.definition,
        steps[key].inputs,
        {},
        entries=frozenset({"annotations"}),
        workflow_defaults=workflow_defaults_at(flat, key, read),
        types=TYPES,
    )
    assert prepared.ready
    assert (prepared.inputs[0].source, prepared.inputs[0].value) == (
        ValueSource.WORKFLOW_DEFAULT,
        "Child default",
    )
    assert (run.sources["feedback"], run.values["feedback"]) == (
        prepared.inputs[0].source,
        prepared.inputs[0].value,
    )
