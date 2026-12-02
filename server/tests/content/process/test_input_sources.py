"""Where each step input's value comes from (ADR-0032 D4, D7; Johannes, 27 Oct, point 8;
built provisionally, awaiting acceptance): a default fills a wired input whose step gave
nothing; an input a step that has not run will fill says so, and the step waits for it;
the inputs that step lacks are asked at the step that waits, through the chain, and a
cycle ends. Tool parameters take this run's values. Fictional content only."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final, cast

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.datatypes.type_refs import GivenType, TypeRef
from dmw.content.process.declarations.fitting import (
    DisabledCode,
)
from dmw.content.process.declarations.input_sources import (
    NOTHING_RAN,
    WiringFacts,
    step_plans,
)
from dmw.content.process.declarations.item_references import (
    picked_annotation_set,
    picked_reference,
    takes_annotation_set,
)
from dmw.content.process.declarations.model import InputDeclaration, WorkflowInputDeclaration
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.declarations.step_values import step_values
from dmw.content.process.declarations.value_sources import ValueSource
from dmw.content.process.declarations.workflow_declarations import WorkflowDeclarations
from dmw.content.process.declarations.workflow_readiness import readiness
from dmw.content.process.flattening import FlatStep, FlatWorkflow
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.tools import parse_tool
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.workflows import StepStart, WorkflowRole
from dmw.content.services.process.process_listing import WorkflowListingEntry
from dmw.content.services.process.workflow_preparation import PrepareIntent, prepared_workflow
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from tests.content.fictional_definitions import proposal_step
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.threads.process_support import tool_step

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.declarations.input_sources import StepPlan
    from dmw.content.process.steps import AgentStepDefinition

TYPES: Final = core_types()
PROMPT: Final = f"{ItemId.generate()}@{'b' * 40}"
FEEDBACK: Final = InputDeclaration(
    name="feedback",
    accepts=(TypeRef.of_stored(ValueKind.TEXT),),
    required=True,
    label="Feedback",
    description="",
)
NOTES: Final = InputDeclaration(
    name="annotations",
    accepts=(TypeRef.of_stored(ValueKind.TEXT),),
    required=True,
    label="Notes",
    description="Notes nothing wires: the person gives them.",
)


def _step(*inputs: InputDeclaration) -> AgentStepDefinition:
    definition = cast("AgentStepDefinition", proposal_step(PROMPT).definition)
    return definition.model_copy(update={"declared_inputs": inputs})


def _flat(*steps: tuple[str, AgentStepDefinition, dict[str, tuple[str, str]]]) -> FlatWorkflow:
    reference = VersionRef.parse(f"{ItemId.generate()}@{'c' * 40}")
    return FlatWorkflow(
        workflow=reference,
        steps=tuple(
            FlatStep(
                key=key,
                step=reference,
                definition=definition,
                role=WorkflowRole.MAIN,
                start=StepStart.ON_REQUEST,
                input_bindings=MappingProxyType(wires),
                enclosing=(),
            )
            for key, definition, wires in steps
        ),
        exports=MappingProxyType({}),
        sub_workflows=MappingProxyType({}),
        resolved_outcomes=None,
    )


def _plans(
    flat: FlatWorkflow,
    facts: WiringFacts = NOTHING_RAN,
    defaults: dict[str, JsonValue] | None = None,
) -> dict[str, StepPlan]:
    declarations = {step.key: step_declarations(step.definition, None) for step in flat.steps}
    plans = step_plans(flat, declarations, defaults or {}, facts, types=TYPES)
    return {plan.key: plan for plan in plans}


def _source(plan: StepPlan, name: str) -> tuple[ValueSource, JsonValue]:
    (item,) = [item for item in plan.inputs if item.declaration.name == name]
    return item.source, item.value


# "outline" needs notes from the person; "draft" is filled by "outline"; "polish" by "draft".
CHAIN: Final = _flat(
    ("outline", _step(NOTES), {}),
    ("draft", _step(FEEDBACK), {"feedback": ("outline", "result")}),
    ("polish", _step(FEEDBACK), {"feedback": ("draft", "result")}),
)


def test_an_input_a_later_step_fills_says_so_and_the_step_waits_for_it() -> None:
    plans = _plans(CHAIN)

    assert _source(plans["draft"], "feedback") == (ValueSource.WIRED_PENDING, None)
    assert plans["draft"].inputs[0].wired_from == ("outline", "result")
    assert plans["draft"].waits_for == ("outline",)
    assert plans["draft"].reasons == ()
    assert not plans["draft"].ready
    assert plans["outline"].waits_for == ()
    assert [(reason.code, reason.input) for reason in plans["outline"].reasons] == [
        (DisabledCode.MISSING_INPUT, "annotations")
    ]


def test_what_the_steps_waited_for_lack_is_asked_through_the_chain() -> None:
    plans = _plans(CHAIN)

    for waiting in ("draft", "polish"):
        assert [item.destination for item in plans[waiting].asked] == ["outline.annotations"]
    assert plans["outline"].asked == ()

    given = _plans(CHAIN, WiringFacts(values={"outline.annotations": "Three fictional notes"}))
    assert _source(given["outline"], "annotations") == (
        ValueSource.RUN_VALUE,
        "Three fictional notes",
    )
    assert given["outline"].ready
    assert given["polish"].asked == ()


def test_a_wired_output_fills_the_input_and_the_next_step_is_ready() -> None:
    facts = WiringFacts(
        produced=frozenset({("outline", "result")}),
        settled=frozenset({"outline"}),
        outputs={("outline", "result"): "Three points about harbour fees."},
    )
    plans = _plans(CHAIN, facts)

    assert _source(plans["draft"], "feedback") == (
        ValueSource.WIRED_OUTPUT,
        "Three points about harbour fees.",
    )
    assert plans["draft"].ready
    assert plans["polish"].waits_for == ("draft",)


def test_a_default_fills_a_wired_input_whose_step_gave_nothing() -> None:
    gave_nothing = WiringFacts(settled=frozenset({"outline"}))
    defaults: dict[str, JsonValue] = {"draft.feedback": "Keep it short."}

    pending = _plans(CHAIN, NOTHING_RAN, defaults)["draft"]
    assert _source(pending, "feedback") == (ValueSource.WIRED_PENDING, None)
    assert pending.inputs[0].default == "Keep it short."

    filled = _plans(CHAIN, gave_nothing, defaults)["draft"]
    assert _source(filled, "feedback") == (ValueSource.WORKFLOW_DEFAULT, "Keep it short.")
    assert filled.inputs[0].wired_from == ("outline", "result")
    assert filled.ready

    unfilled = _plans(CHAIN, gave_nothing)["draft"]
    assert [reason.code for reason in unfilled.reasons] == [DisabledCode.MISSING_INPUT]


def test_a_cycle_of_waiting_steps_ends() -> None:
    # Flattening refuses a wire to a later step; the plan still ends if it gets one.
    flat = _flat(
        ("first", _step(FEEDBACK, NOTES), {"feedback": ("second", "result")}),
        ("second", _step(FEEDBACK), {"feedback": ("first", "result")}),
    )
    plans = _plans(flat)

    assert plans["second"].waits_for == ("first",)
    assert [item.destination for item in plans["second"].asked] == ["first.annotations"]
    assert plans["first"].asked == ()


def test_a_tool_steps_parameters_take_this_runs_values() -> None:
    tool = parse_tool(TOOL_FILE.encode()).content
    step = tool_step(f"{ItemId.generate()}@{'d' * 40}").definition
    inputs = step_declarations(step, tool.interface()).inputs

    def fitted(values: dict[str, JsonValue]) -> tuple[object, object, object]:
        result = step_values(step, inputs, values, workflow_defaults={}, types=TYPES)
        problems = [(problem.code, problem.input) for problem in result.problems]
        return dict(result.values), dict(result.sources), problems

    assert fitted({}) == (
        {"case_sensitive": False},
        {"case_sensitive": ValueSource.STEP_DEFAULT},
        [],
    )
    assert fitted({"case_sensitive": True}) == (
        {"case_sensitive": True},
        {"case_sensitive": ValueSource.RUN_VALUE},
        [],
    )
    assert fitted({"case_sensitive": "yes"})[2] == [(DisabledCode.INVALID_VALUE, "case_sensitive")]


def test_a_run_waits_for_a_wired_step_that_has_not_run_and_then_takes_the_default() -> None:
    draft = CHAIN.steps[1].definition
    inputs = step_declarations(draft, None).inputs

    def fitted(facts: WiringFacts) -> tuple[object, object]:
        result = step_values(
            draft,
            inputs,
            {},
            workflow_defaults={"feedback": "Keep it short."},
            types=TYPES,
            wires=CHAIN.steps[1].input_bindings,
            facts=facts,
        )
        return dict(result.values), [problem.code for problem in result.problems]

    assert fitted(NOTHING_RAN) == ({}, [])
    assert fitted(WiringFacts(settled=frozenset({"outline"}))) == (
        {"feedback": "Keep it short."},
        [],
    )
    produced = WiringFacts(
        produced=frozenset({("outline", "result")}), settled=frozenset({"outline"})
    )
    assert fitted(produced) == ({}, [])


def test_a_start_value_by_an_exposed_inputs_destination_is_checked_as_that_input() -> None:

    notes = WorkflowInputDeclaration(**NOTES.model_dump(), destination="outline.annotations")
    entry = WorkflowListingEntry(
        reference=CHAIN.workflow,
        name="Summarise an interview",
        description="",
        step_count=3,
        declarations=WorkflowDeclarations(
            inputs=(notes,), outputs=(), inputs_derived=False, resolved=True
        ),
        step_declarations={
            step.key: step_declarations(step.definition, None) for step in CHAIN.steps
        },
        flat=CHAIN,
        workflow_defaults={},
        kind_class=DMWP.term("Workflow").value,
    )

    def reasons(values: dict[str, JsonValue]) -> list[tuple[DisabledCode, str | None]]:
        intent = PrepareIntent(
            version=CollectionVersionRef.parse(f"{ItemId.generate()}@{'e' * 40}"),
            available=(),
            wanted_output=None,
            workflow=CHAIN.workflow,
            values=values,
        )
        prepared = prepared_workflow(entry, intent, TYPES, ())
        return [(reason.code, reason.input) for reason in prepared.readiness.reasons]

    assert reasons({"outline.annotations": 42}) == [(DisabledCode.INVALID_VALUE, "annotations")]
    assert reasons({"outline.annotations": "Three fictional notes"}) == []
    assert reasons({"annotations": "Three fictional notes"}) == []


def test_a_reference_picked_for_an_item_input_is_given_and_text_stays_text() -> None:
    """F38: the picker sends a version reference for an item input, and the run reads the
    item it names, so the plan counts it as given; where the input also takes text, the
    text is the value. Anything else that does not fit stays an invalid value."""
    item = InputDeclaration(
        name="feedback",
        accepts=(TypeRef.of_stored(ValueKind.ITEM),),
        required=True,
        label="Feedback",
        description="",
    )
    reference = f"{ItemId.generate()}@{'d' * 40}"
    flat = _flat(("comment", _step(item), {}))

    picked = _plans(flat, WiringFacts(values={"comment.feedback": reference}))["comment"]
    assert (picked.reasons, picked.ready) == ((), True)
    assert picked.inputs[0].takes_item, "the web app offers the library picker (F38)"
    assert picked_reference(item, reference, TYPES) == VersionRef.parse(reference)

    either = item.model_copy(update={"accepts": (TypeRef.of_stored(ValueKind.TEXT), *item.accepts)})
    assert picked_reference(either, reference, TYPES) is None

    typed = _plans(flat, WiringFacts(values={"comment.feedback": "not a reference"}))["comment"]
    assert [reason.code for reason in typed.reasons] == [DisabledCode.INVALID_VALUE]


def test_an_annotation_set_picked_for_an_annotations_input_is_given() -> None:
    """#230: an annotations input takes a picked annotation set by the version reference F38's
    picker sends; the run reads the set's annotations if module B says it fits, so the plan
    counts it as given. Prose is never an annotations value."""
    evidence = InputDeclaration(
        name="annotations",  # the slot the fixture step's prompt reads
        accepts=(TypeRef.of_stored(ValueKind.ANNOTATIONS),),
        required=True,
        label="Annotated entries",
        description="",
    )
    reference = f"{ItemId.generate()}@{'e' * 40}"
    flat = _flat(("draft", _step(evidence), {}))

    picked = _plans(flat, WiringFacts(values={"draft.annotations": reference}))["draft"]
    assert (picked.reasons, picked.ready) == ((), True)
    assert picked.inputs[0].takes_annotation_set, "the web app offers the set picker"
    assert not picked.inputs[0].takes_item
    assert picked_annotation_set(evidence, reference, TYPES) == VersionRef.parse(reference)
    assert picked_reference(evidence, reference, TYPES) is None, "never read as a library item"

    # Sol r1 finding 3: where text is also accepted, a reference stays text, so no picker.
    mixed = evidence.model_copy(
        update={"accepts": (*evidence.accepts, TypeRef.of_stored(ValueKind.TEXT))}
    )
    assert not takes_annotation_set(mixed, TYPES)
    assert picked_annotation_set(mixed, reference, TYPES) is None
    # Sol r1 finding 2: a Workflow input that fills it offers the picker at the start too.
    exposed = WorkflowInputDeclaration(**evidence.model_dump(), destination="draft.annotations")
    (prepared,) = readiness((exposed,), (), {}, {}, {}, types=TYPES).inputs
    assert prepared.takes_annotation_set

    prose = _plans(flat, WiringFacts(values={"draft.annotations": "Some annotated entries"}))
    assert [reason.code for reason in prose["draft"].reasons] == [DisabledCode.INVALID_VALUE]
    assert picked_annotation_set(FEEDBACK, reference, TYPES) is None


def test_a_person_picks_the_entry_an_input_reads_while_nothing_at_hand_fills_it() -> None:
    """F-2 (WD-1+3): an input that takes a corpus entry, such as a document, asks a person to
    pick one ("Which entry?") while the Thread works on none; the Thread's corpus is no
    entry, and a bound subject fills the input."""

    def binding(name: str, base: BaseType) -> InputDeclaration:
        return InputDeclaration(
            name=name, accepts=(TypeRef.of_base(base),), required=True, label=name, description=""
        )

    flat = _flat(
        (
            "extract",
            _step(binding("units", BaseType.DOCUMENT), binding("corpus", BaseType.CORPUS)),
            {},
        )
    )
    unbound = _plans(flat)["extract"]
    assert {item.declaration.name: item.asks_entry for item in unbound.inputs} == {
        "units": True,
        "corpus": False,
    }

    subject = WiringFacts(available=(GivenType(types=(BaseType.DOCUMENT.value,)),))
    bound = _plans(flat, subject)["extract"]
    assert [item.asks_entry for item in bound.inputs] == [False, False]
