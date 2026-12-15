"""Spec: Q1 option A (Johannes, 3 Nov, 09:06, via the orchestrator; IM-THREAD, "changeable per Run
like any input", 29 Oct): every part a step's prompt fills from one project item (its guideline,
label list, corpus description) is a step input that defaults to what the step reads, by the
project's role or the item it names, so a Run can give another version of it. Pure: module B's
declarations and plans, over fictional definitions."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.datatypes.type_model import core_types, item_class
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.fitting import DisabledCode
from dmw.content.process.declarations.input_sources import WiringFacts, step_plans
from dmw.content.process.declarations.item_references import item_read_selector
from dmw.content.process.declarations.model import WorkflowInputDeclaration
from dmw.content.process.declarations.part_inputs import selector_inputs
from dmw.content.process.declarations.step_declarations import item_read_inputs, step_declarations
from dmw.content.process.declarations.value_sources import ValueSource
from dmw.content.process.declarations.workflow_declarations import WorkflowDeclarations
from dmw.content.process.declarations.workflow_readiness import readiness
from dmw.content.process.flattening import FlatStep, FlatWorkflow
from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.content.process.steps import AgentStepDefinition
from dmw.content.process.workflows import StepStart, WorkflowRole
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.services.process.process_listing import WorkflowListingEntry
from dmw.content.services.process.workflow_preparation import PrepareIntent, prepared_workflow
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from tests.threads.fictional_threads import annotation_step

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.declarations.fitting import Readiness
    from dmw.content.process.declarations.input_sources import PlannedInput, StepPlan
    from dmw.content.services.process.workflow_preparation import PreparedWorkflow

TYPES: Final = core_types()
_EX: Final = "https://example.org/fictional/archives#"
LABELS_ITEM: Final = str(ItemId.generate())
PICKED_GUIDELINE: Final = f"{ItemId.generate()}@{'d' * 40}"


def _step() -> AgentStepDefinition:
    """The fictional annotation step: the entry, a label list it names by item, and a
    guideline it reads through the project's role."""
    step = annotation_step(f"{ItemId.generate()}@{'b' * 40}", LABELS_ITEM, required=False)
    definition = step.definition
    assert isinstance(definition, AgentStepDefinition)
    guideline = {
        "source": "selector",
        "selector": {"kind": "item", "version": 1, "item": {"role": "annotation_guideline"}},
    }
    placeholders = {**definition.model_dump(mode="json")["placeholders"], "guideline": guideline}
    return AgentStepDefinition.model_validate(
        {**definition.model_dump(mode="json"), "placeholders": placeholders}
    )


def _plan(
    values: dict[str, JsonValue] | None = None,
    defaults: dict[str, JsonValue] | None = None,
    bound_roles: frozenset[str] | None = None,
) -> StepPlan:
    definition = _step()
    reference = VersionRef.parse(f"{ItemId.generate()}@{'c' * 40}")
    flat = FlatWorkflow(
        workflow=reference,
        steps=(
            FlatStep(
                key="annotate",
                step=reference,
                definition=definition,
                role=WorkflowRole.MAIN,
                start=StepStart.AUTOMATIC,
                input_bindings=MappingProxyType({}),
                enclosing=(),
            ),
        ),
        exports=MappingProxyType({}),
        sub_workflows=MappingProxyType({}),
        resolved_outcomes=None,
    )
    facts = WiringFacts(
        values=MappingProxyType({f"annotate.{k}": v for k, v in (values or {}).items()}),
        bound_roles=bound_roles,
    )
    declarations = {"annotate": step_declarations(definition, None)}
    defaults_by_destination = {f"annotate.{k}": v for k, v in (defaults or {}).items()}
    (plan,) = step_plans(flat, declarations, defaults_by_destination, facts, types=TYPES)
    return plan


def _input(plan: StepPlan, name: str) -> PlannedInput:
    (found,) = [item for item in plan.inputs if item.declaration.name == name]
    return found


def test_each_part_read_from_one_project_item_is_an_optional_input_of_that_kind() -> None:
    inputs = {item.name: item for item in step_declarations(_step(), None).inputs}

    guideline, labels = inputs["guideline"], inputs["labels"]
    assert (guideline.required, labels.required) == (False, False)
    assert guideline.default == {"role": "annotation_guideline"}
    assert labels.default == {"item": LABELS_ITEM}
    assert [accepted.type for accepted in labels.accepts] == [
        item_class(ProjectItemKind.LABEL_LIST)
    ]
    assert "document" not in inputs, "the entry is the Thread's subject, not an item read"


def test_the_step_reads_its_own_item_until_a_run_gives_another() -> None:
    unchanged = _input(_plan(), "guideline")
    assert (unchanged.source, unchanged.value) == (
        ValueSource.PROJECT_ITEM,
        {"role": "annotation_guideline"},
    )
    assert unchanged.takes_item
    assert not unchanged.asks_person
    assert not [reason for reason in _plan().reasons if reason.input in {"guideline", "labels"}]

    picked = _input(_plan(values={"guideline": PICKED_GUIDELINE}), "guideline")
    assert (picked.source, picked.value) == (ValueSource.RUN_VALUE, PICKED_GUIDELINE)


# Spec: Johannes, 3 Nov, 09:40: "Defaults don't overrule project settings. Defaults can be that
# it is a project setting". For a part read through a role: the Run's value, then the project's
# setting, then a fixed default only where the project assigns nothing to the role. A part the
# step names by item keeps D4's order.
def test_the_projects_setting_comes_before_a_fixed_default_and_a_run_value_before_both() -> None:
    fixed = f"{ItemId.generate()}@{'e' * 40}"
    bound = _input(
        _plan(defaults={"guideline": fixed}, bound_roles=frozenset({"annotation_guideline"})),
        "guideline",
    )
    assert (bound.source, bound.value) == (
        ValueSource.PROJECT_ITEM,
        {"role": "annotation_guideline"},
    )

    unbound = _input(_plan(defaults={"guideline": fixed}, bound_roles=frozenset()), "guideline")
    assert (unbound.source, unbound.value) == (ValueSource.WORKFLOW_DEFAULT, fixed)

    given = _input(
        _plan(
            values={"guideline": PICKED_GUIDELINE},
            defaults={"guideline": fixed},
            bound_roles=frozenset({"annotation_guideline"}),
        ),
        "guideline",
    )
    assert (given.source, given.value) == (ValueSource.RUN_VALUE, PICKED_GUIDELINE)

    named = f"{ItemId.generate()}@{'f' * 40}"
    by_item = _input(_plan(defaults={"labels": named}, bound_roles=frozenset()), "labels")
    assert (by_item.source, by_item.value) == (ValueSource.WORKFLOW_DEFAULT, named)


def test_a_workflow_input_exposing_a_part_read_by_role_takes_the_same_order() -> None:
    """Sol r2 N1: the start form's readiness gives a Workflow input that exposes such a part
    the source a step's plan gives it: the project's setting where the project assigns the
    role, else the fixed default, and a run's value before both. A version given or defaulted
    fits, as it does for the step."""
    (guideline,) = [
        declaration
        for declaration in step_declarations(_step(), None).inputs
        if declaration.name == "guideline"
    ]
    exposed = WorkflowInputDeclaration(**guideline.model_dump(), destination="annotate.guideline")
    fixed = f"{ItemId.generate()}@{'e' * 40}"

    def prepared(bound_roles: frozenset[str], values: dict[str, JsonValue]) -> Readiness:
        return readiness(
            (exposed,),
            (),
            values,
            {"annotate.guideline": guideline.default},
            {"annotate.guideline": fixed},
            types=TYPES,
            item_reads=frozenset({"annotate.guideline"}),
            bound_roles=bound_roles,
        )

    bound = frozenset({"annotation_guideline"})
    outcomes = [
        prepared(bound, {}),
        prepared(frozenset(), {}),
        prepared(bound, {"guideline": PICKED_GUIDELINE}),
    ]
    assert [(item.inputs[0].source, item.inputs[0].value, item.reasons) for item in outcomes] == [
        (ValueSource.PROJECT_ITEM, {"role": "annotation_guideline"}, ()),
        (ValueSource.WORKFLOW_DEFAULT, fixed, ()),
        (ValueSource.RUN_VALUE, PICKED_GUIDELINE, ()),
    ]


# Spec: threads.md T-3a, "Prerequisites are checked once, at start" (Johannes, 30 Nov 13:59,
# "agents useful by default"; users' annotation Runs looped on a 404 for an unbound label_list).
# A part read through a role the project leaves unbound, with no fixed default and no value of
# the Run, keeps both the start and the step from running, and says which input it is.
def test_a_part_read_through_a_role_the_project_leaves_unbound_holds_the_start_and_the_step() -> (
    None
):
    unbound = frozenset[str]()
    reasons = [(reason.code, reason.input) for reason in _plan(bound_roles=unbound).reasons]
    assert (DisabledCode.UNBOUND_ROLE, "guideline") in reasons

    fixed = f"{ItemId.generate()}@{'e' * 40}"
    for plan in (
        _plan(values={"guideline": PICKED_GUIDELINE}, bound_roles=unbound),
        _plan(defaults={"guideline": fixed}, bound_roles=unbound),
        _plan(bound_roles=frozenset({"annotation_guideline"})),
    ):
        assert not [reason for reason in plan.reasons if reason.input == "guideline"]

    (guideline,) = [
        declaration
        for declaration in step_declarations(_step(), None).inputs
        if declaration.name == "guideline"
    ]
    exposed = WorkflowInputDeclaration(**guideline.model_dump(), destination="annotate.guideline")
    start = readiness(
        (exposed,),
        (),
        {},
        {"annotate.guideline": guideline.default},
        {},
        types=TYPES,
        item_reads=frozenset({"annotate.guideline"}),
        bound_roles=unbound,
    )
    assert not start.ready
    assert [(reason.code, reason.input) for reason in start.reasons] == [
        (DisabledCode.UNBOUND_ROLE, "guideline")
    ]


def _start(
    definition: AgentStepDefinition, values: dict[str, JsonValue], bound: frozenset[str]
) -> PreparedWorkflow:
    """The start of a one-step Workflow that exposes no input of its own."""
    reference = VersionRef.parse(f"{ItemId.generate()}@{'c' * 40}")
    step = FlatStep(
        key="annotate",
        step=reference,
        definition=definition,
        role=WorkflowRole.MAIN,
        start=StepStart.AUTOMATIC,
        input_bindings=MappingProxyType({}),
        enclosing=(),
    )
    flat = FlatWorkflow(
        workflow=reference,
        steps=(step,),
        exports=MappingProxyType({}),
        sub_workflows=MappingProxyType({}),
        resolved_outcomes=None,
    )
    entry = WorkflowListingEntry(
        reference=reference,
        name="Annotate an entry",
        description="",
        step_count=1,
        declarations=WorkflowDeclarations(
            inputs=(), outputs=(), inputs_derived=False, resolved=True
        ),
        step_declarations={"annotate": step_declarations(definition, None)},
        flat=flat,
        workflow_defaults={},
        kind_class=DMWP.term("Workflow").value,
    )
    intent = PrepareIntent(
        version=CollectionVersionRef.parse(f"{ItemId.generate()}@{'e' * 40}"),
        available=(),
        wanted_output=None,
        workflow=reference,
        values=values,
    )
    return prepared_workflow(entry, intent, TYPES, (), bound_roles=bound)


def test_the_start_asks_for_an_unbound_part_the_workflow_does_not_expose() -> None:
    """T-3a: checked once, at start, for every step, not only where the Workflow exposes
    the part as its own input; the start form then names it and takes a value for this Run."""
    unbound = _start(_step(), {}, frozenset())
    assert [(reason.code, reason.input) for reason in unbound.readiness.reasons] == [
        (DisabledCode.UNBOUND_ROLE, "annotate.guideline")
    ]
    assert [asked.destination for asked in unbound.asked] == ["annotate.guideline"]

    given = _start(_step(), {"annotate.guideline": PICKED_GUIDELINE}, frozenset())
    assert given.readiness.ready
    assert _start(_step(), {}, frozenset({"annotation_guideline"})).readiness.ready


def test_a_part_the_start_asks_for_through_an_unbound_role_is_required() -> None:
    """The rehearsal of 14 Dec (w37): in a project that sets no guideline, Start needs one, so
    the start form must not call the field optional; picking one keeps it required."""
    unbound = _start(_step(), {}, frozenset())
    assert [asked.input.declaration.required for asked in unbound.asked] == [True]
    given = _start(_step(), {"annotate.guideline": PICKED_GUIDELINE}, frozenset())
    assert [asked.input.declaration.required for asked in given.asked] == [True]


def test_the_start_names_an_unbound_part_a_step_reads_but_does_not_store_as_an_input() -> None:
    """Sol r1 P1-3: a step whose stored inputs leave the part out still reads it when its
    prompt renders, so the start names it, though no value of the Run can stand in."""
    whole = _step()
    stored = tuple(
        declaration
        for declaration in step_declarations(whole, None).inputs
        if declaration.name != "guideline"
    )
    definition = whole.model_copy(update={"declared_inputs": stored})

    unbound = _start(definition, {}, frozenset())
    assert [(reason.code, reason.input) for reason in unbound.readiness.reasons] == [
        (DisabledCode.UNBOUND_ROLE, "annotate.guideline")
    ]
    assert _start(definition, {}, frozenset({"annotation_guideline"})).readiness.ready


def test_a_step_that_stores_its_inputs_takes_an_item_read_only_where_it_declares_it() -> None:
    """Sol r1 S3: stored declarations are as stored; a part read from the project is an input
    of such a step only under a declared name, so nothing maps a part to an input it lacks."""
    definition = _step()
    derived = step_declarations(definition, None).inputs
    subject = next(declaration for declaration in derived if declaration.name == "subject")
    guideline = next(declaration for declaration in derived if declaration.name == "guideline")
    without = definition.model_copy(update={"declared_inputs": (subject,)})
    assert item_read_inputs(without) == {}
    declaring = definition.model_copy(update={"declared_inputs": (subject, guideline)})
    assert list(item_read_inputs(declaring)) == ["guideline"]


def test_a_value_for_an_item_read_names_a_version_or_is_refused() -> None:
    """Sol r1 S4: a run's value for a part read from the project is read as the version it
    names; one that names none is refused, never read as the project's item instead."""
    read = item_read_inputs(_step())["guideline"]
    pinned = {"version": PICKED_GUIDELINE}
    selector = item_read_selector(read, "guideline", PICKED_GUIDELINE)
    assert selector.model_dump(mode="json")["item"] == pinned
    item_value: JsonValue = {"ref": PICKED_GUIDELINE, "kind": "artifact", "content": "A guideline."}
    assert item_read_selector(read, "guideline", item_value).model_dump(mode="json")["item"] == (
        pinned
    )
    with pytest.raises(DmwError) as refused:
        item_read_selector(read, "guideline", {"kind": "artifact", "content": "No version."})
    assert refused.value.details["field"] == "input_values.guideline"


def test_a_long_placeholder_name_that_a_slot_has_still_makes_a_key_name() -> None:
    """Sol r1 S5: the name an item read takes stays a key name (at most 63 characters)."""
    long_name = "g" * 63
    definition = _step()
    dumped = definition.model_dump(mode="json")
    placeholders = dict(dumped["placeholders"])
    placeholders[long_name] = placeholders.pop("guideline")
    placeholders["slot_reader"] = {"source": "input", "input": long_name}
    inputs = {long_name: {"accepts": ["text"], "required": False}}
    taking = AgentStepDefinition.model_validate(
        {**dumped, "placeholders": placeholders, "inputs": inputs}
    )
    (name,) = [
        name for name, read in item_read_inputs(taking).items() if read.placeholder == long_name
    ]
    assert name != long_name
    assert len(name) <= 63


def test_a_part_that_shows_an_inputs_content_names_that_input() -> None:
    """Spec: #231 (the orchestrator's brief of 25 Nov): each document and example collection
    an agent step receives shows once. The entries' text belongs to the subject's binding, and
    the examples a ranking names to the ranking's input; a part that reads one item by itself
    (the label list) names none, so it keeps its own preview."""
    definition = _step().model_dump(mode="json")
    ranked = {
        "source": "selector",
        "selector": {
            "kind": "few_shot_examples",
            "version": 1,
            "examples": {"source": "ranking", "input": "similar"},
            "maximum_examples": 3,
            "include_notes": False,
        },
    }
    step = AgentStepDefinition.model_validate(
        {
            **definition,
            "inputs": {"similar": {"accepts": ["item_refs"], "required": False}},
            "placeholders": {**definition["placeholders"], "examples": ranked},
        }
    )
    subject = next(
        item.name
        for item in step_declarations(step, None).inputs
        if item.name.startswith("subject")
    )
    assert selector_inputs(step) == {"document": subject, "examples": "similar"}

    # A step that stores its declarations names its binding itself: the entries' text shows there.
    stored = tuple(
        item.model_copy(update={"name": "entry"}) if item.name == subject else item
        for item in step_declarations(step, None).inputs
    )
    named = step.model_copy(update={"declared_inputs": stored})
    assert selector_inputs(named) == {"document": "entry", "examples": "similar"}


def test_the_subject_part_finds_its_binding_by_the_runs_project_types() -> None:
    """Spec: #231, Sol r2 N1: the planner tells a project's own corpus type from the subject by
    the Run's pinned types, so the entries' text shows under the subject's card, never under a
    corpus binding declared before it."""
    definition = _step()
    derived = step_declarations(definition, None).inputs
    subject = next(item for item in derived if item.name.startswith("subject"))
    archive = subject.model_copy(
        update={"name": "archive", "accepts": (TypeRef(type=f"{_EX}ArchiveCorpus"),)}
    )
    stored = definition.model_copy(update={"declared_inputs": (archive, *derived)})
    module = f"""
@prefix dmwp: <{PROCESS_NAMESPACE}> .
@prefix ex: <{_EX}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:ArchiveCorpus a owl:Class ; rdfs:subClassOf dmwp:Corpus .
""".encode()
    parsed = OxigraphRdfSyntax().parse_turtle(module, maximum_triples=20)
    types = core_types().extended(parsed.triples)
    assert selector_inputs(stored, types) == {"document": subject.name}
