"""Spec: F126 (ADR-0040, built provisionally, awaiting acceptance), the match half, in the one
fit owner. A switch offers a Workflow what a Thread's steps made so far: its first step must
take one of those, as a start's first step must take the document it starts from (F123); an
input takes an output only if it takes each type the output may be (D7); each slot nothing
else fills carries the newest output it takes, unless the person chose another; and a
carried input is planned as carried, never as missing. Pure; fictional definitions."""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.fitting import (
    DisabledCode,
    offered_output,
    takes,
    workflow_eligible,
)
from dmw.content.process.declarations.input_sources import (
    NOTHING_RAN,
    WiringFacts,
    carry_candidates,
    step_plans,
)
from dmw.content.process.declarations.model import InputDeclaration, WorkflowInputDeclaration
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.declarations.value_sources import ValueSource
from dmw.content.process.declarations.workflow_declarations import WorkflowDeclarations
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.value_kinds import ValueKind
from dmw.content.services.process.process_listing import WorkflowListingEntry
from dmw.content.services.process.workflow_preparation import (
    MadeOutput,
    PrepareIntent,
    prepared_workflow,
)
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import CollectionVersionRef
from tests.content.process.test_input_sources import CHAIN, NOTES, TYPES

if TYPE_CHECKING:
    from dmw.content.process.declarations.fitting import Offered
    from dmw.content.process.declarations.input_sources import StepPlan

TEXT: Final = TypeRef.of_stored(ValueKind.TEXT)
ANNOTATIONS: Final = TypeRef.of_stored(ValueKind.ANNOTATIONS)
LIMIT: Final = InputDeclaration(
    name="limit",
    accepts=(TypeRef.of_base(BaseType.INTEGER),),
    required=True,
    label="Limit",
    description="",
)


def _plans(facts: WiringFacts = NOTHING_RAN) -> tuple[StepPlan, ...]:
    declarations = {step.key: step_declarations(step.definition, None) for step in CHAIN.steps}
    return step_plans(CHAIN, declarations, {}, facts, types=TYPES)


def test_an_input_takes_an_output_only_if_it_takes_each_type_the_output_may_be() -> None:
    assert takes(offered_output((TEXT,)), NOTES, TYPES)
    assert not takes(offered_output((TEXT, ANNOTATIONS)), NOTES, TYPES)
    assert not takes(offered_output((ANNOTATIONS,)), NOTES, TYPES)


def test_a_switch_offers_the_workflows_whose_first_step_takes_an_output_made_so_far() -> None:
    made: tuple[Offered, ...] = (offered_output((ANNOTATIONS,)), offered_output((TEXT,)))

    def offered(first_step: InputDeclaration) -> bool:
        return workflow_eligible(
            (), (), (), None, TYPES, first_step_inputs=(first_step,), begins_with=made
        )

    assert offered(NOTES)
    assert not offered(LIMIT)


def test_the_first_steps_open_slots_carry_the_newest_output_each_takes() -> None:
    """In CHAIN, `outline.annotations` is a slot nothing fills; `draft.feedback` is wired to
    `outline`, so no earlier output is carried into it. The same open slot in a later step
    is not carried: a type such as text doesn't say which output it means, so the step asks
    for it when it is due (W-7 B). Here `outline` is put second to show that."""
    made = (offered_output((TEXT,)), offered_output((ANNOTATIONS,)), offered_output((TEXT,)))
    outline, draft, polish = _plans()

    assert carry_candidates((outline, draft, polish), made, TYPES) == {
        "outline.annotations": (2, 0)
    }
    assert carry_candidates((draft, outline), made, TYPES) == {}


def test_an_optional_open_slot_carries_nothing() -> None:
    """An optional input may stay empty, so an earlier output of its type is not put in it:
    a comment would otherwise begin with the findings made before (walk 12, N7)."""
    made = (offered_output((TEXT,)),)
    outline, draft, polish = _plans()
    optional = replace(
        outline,
        inputs=tuple(
            replace(item, declaration=item.declaration.model_copy(update={"required": False}))
            for item in outline.inputs
        ),
    )

    assert carry_candidates((optional, draft, polish), made, TYPES) == {}


def test_a_carried_input_is_planned_as_carried_and_a_run_value_still_wins() -> None:
    carried = WiringFacts(carried=MappingProxyType({"outline.annotations": "Earlier notes"}))
    outline = _plans(carried)[0]

    (notes,) = outline.inputs
    assert (notes.source, notes.value) == (ValueSource.CARRIED_OUTPUT, "Earlier notes")
    assert outline.reasons == ()

    given = WiringFacts(
        values=MappingProxyType({"outline.annotations": "Typed here"}),
        carried=MappingProxyType({"outline.annotations": "Earlier notes"}),
    )
    (typed,) = _plans(given)[0].inputs
    assert (typed.source, typed.value) == (ValueSource.RUN_VALUE, "Typed here")


def test_a_produced_wire_fills_a_carried_slot_first_as_the_run_reads_it() -> None:
    """A branch can give a carried slot a wire that produced, such as `@fork_point` (Sol
    S11): the plan says what the run reads. In CHAIN, `draft.feedback` is wired to
    `outline`; while that hasn't produced, the carried output fills it."""
    carried = MappingProxyType({"draft.feedback": "Earlier notes"})
    produced = WiringFacts(
        produced=frozenset({("outline", "result")}),
        settled=frozenset({"outline"}),
        outputs={("outline", "result"): "Three points about harbour fees."},
        carried=carried,
    )
    (wired,) = _plans(produced)[1].inputs
    assert (wired.source, wired.value) == (
        ValueSource.WIRED_OUTPUT,
        "Three points about harbour fees.",
    )

    (pending,) = _plans(WiringFacts(carried=carried))[1].inputs
    assert (pending.source, pending.value) == (ValueSource.CARRIED_OUTPUT, "Earlier notes")


def test_the_person_may_choose_another_fitting_output_but_not_one_the_input_does_not_take() -> None:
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
    made = (
        MadeOutput(step=None, part="answer", kind=ValueKind.TEXT, preview="First notes"),
        MadeOutput(step=None, part="result", kind=ValueKind.ANNOTATIONS, preview="Annotations"),
        MadeOutput(step=None, part="answer", kind=ValueKind.TEXT, preview="Later notes"),
    )
    offered = tuple(offered_output((TypeRef.of_stored(item.kind),)) for item in made)

    def prepare(carried: dict[str, int]) -> tuple[list[tuple[str, int]], list[DisabledCode]]:
        intent = PrepareIntent(
            version=CollectionVersionRef.parse(f"{ItemId.generate()}@{'e' * 40}"),
            available=(),
            wanted_output=None,
            workflow=CHAIN.workflow,
            values={},
            made=made,
            carried=carried,
        )
        prepared = prepared_workflow(entry, intent, TYPES, offered)
        return (
            [(item.destination, item.output) for item in prepared.carried],
            [reason.code for reason in prepared.readiness.reasons],
        )

    assert prepare({}) == ([("outline.annotations", 2)], [])
    assert prepare({"outline.annotations": 0}) == ([("outline.annotations", 0)], [])
    assert prepare({"outline.annotations": 1}) == (
        [("outline.annotations", 2)],
        [DisabledCode.INVALID_VALUE],
    )
