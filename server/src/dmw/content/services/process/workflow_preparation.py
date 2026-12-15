"""How one Workflow is prepared for a start, or for a Thread's switch to it (ADR-0032 D4, D7;
F28, F126; built provisionally, awaiting acceptance): what `ProcessContractService.prepare`
returns for each Workflow, split out of the service.

- Its exposed inputs, their values and value sources, its readiness, the reasons Run is
  disabled, and its start form as JSON Schema (F28, F31).
- Its steps' plans before anything ran (`input_sources.py`), and the step inputs nothing
  fills, which the start asks for by destination (Johannes, 27 Oct, point 8).
- With the outputs a Thread's steps made so far (F126): each input they can fill carries
  one, the person's choice or the newest that fits, and is planned as `carried_output`.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.content.process.datatypes.base_types import stored_type
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.fitting import (
    DisabledCode,
    DisabledReason,
    Readiness,
    is_context_input,
    offered_output,
)
from dmw.content.process.declarations.form_schema import form_schema
from dmw.content.process.declarations.input_sources import (
    AskedInput,
    StepPlan,
    WiringFacts,
    carry_candidates,
    step_plans,
)
from dmw.content.process.declarations.item_reads import item_reads
from dmw.content.process.declarations.model import DESTINATION_SEPARATOR
from dmw.content.process.declarations.step_declarations import item_read_inputs
from dmw.content.process.declarations.value_sources import ValueSource, unbound_role
from dmw.content.process.declarations.workflow_readiness import readiness, unresolved
from dmw.content.process.definition_values import RoleItemSelector
from dmw.content.services.process.process_listing import step_version_declarations
from dmw.content.services.process.run_versions import definition_reader
from dmw.content.services.process.version_catalog import searched_modules
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.datatypes.type_refs import GivenType
    from dmw.content.process.declarations.fitting import Offered
    from dmw.content.process.declarations.input_sources import PlannedInput
    from dmw.content.process.declarations.model import WorkflowInputDeclaration
    from dmw.content.process.declarations.step_declarations import StepDeclarations
    from dmw.content.process.flattening import FlatWorkflow
    from dmw.content.process.value_kinds import ValueKind
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.process_listing import WorkflowListingEntry
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


@dataclass(frozen=True, slots=True)
class MadeOutput:
    """An output a step of a Thread made, which a switch offers another Workflow (F126)."""

    step: VersionRef | None
    """The step version that made it, whose declared output types it; `None` when no step
    version is known, and then its value kind types it."""
    part: str
    kind: ValueKind
    preview: JsonValue
    """What it gave, as far as the caller shows it; a carried input is prefilled with it."""


@dataclass(frozen=True, slots=True)
class PrepareIntent:
    """What a start, an import, an authoring entry point or a Thread's switch to another
    Workflow has at hand (D7, F126)."""

    version: CollectionVersionRef
    available: tuple[GivenType, ...]
    """What it starts from: a document, a segment of a type, a corpus, a value."""
    wanted_output: TypeRef | None
    """What it wants made: a corpus import, an item of a kind; `None`: anything."""
    workflow: VersionRef | None
    """The Workflow picked first; `None` prepares every eligible one."""
    values: Mapping[str, JsonValue]
    """This run's values, by exposed input name, or by destination for a step input no
    exposed input fills (one the start asks for)."""
    started_from: tuple[GivenType, ...] | None = None
    """The part of `available` a start begins with, such as a Thread's documents without
    their corpus (F123); `None`: all of it."""
    made: tuple[MadeOutput, ...] = ()
    """What a Thread's steps made so far, oldest first (F126). When there are any, an
    eligible Workflow begins with one of them, not with `started_from`."""
    carried: Mapping[str, int] = field(default_factory=lambda: MappingProxyType({}))
    """The output the person chose for an input, by destination: an index into `made`. An
    input it can fill that is not named here takes the newest that fits."""


@dataclass(frozen=True, slots=True)
class CarriedInput:
    """An input an output made earlier in the Thread fills (F126)."""

    destination: str
    output: int
    """The index into `PrepareIntent.made` of the output that fills it."""
    candidates: tuple[int, ...]
    """Every output made so far that it takes, newest first."""


@dataclass(frozen=True, slots=True)
class PreparedWorkflow:
    entry: WorkflowListingEntry
    readiness: Readiness
    """Its exposed inputs, and the reasons Run is disabled, its steps' included."""
    steps: tuple[StepPlan, ...]
    """Each step's plan before anything ran."""
    asked: tuple[AskedInput, ...]
    """The step inputs no exposed input fills that need a value from the start: a required
    one nothing fills, or one given by destination."""
    form_schema: dict[str, JsonValue]
    carried: tuple[CarriedInput, ...] = ()
    """The inputs outputs made earlier in the Thread fill, in step order (F126)."""


@dataclass(frozen=True, slots=True)
class Preparation:
    version: CollectionVersionRef
    workflows: tuple[PreparedWorkflow, ...]


def offered_outputs(
    context: ContentContext,
    version: CollectionVersionRef,
    made: tuple[MadeOutput, ...],
    types: TypeModel,
) -> tuple[Offered, ...]:
    """Each output made so far as the types it may be: what its step version declares for
    its part, narrowed to those its value kind holds (the output is known to be one of
    those), else the type of its value kind. Synchronous."""
    if not made:
        return ()
    read = definition_reader(searched_modules(context, version), context.item_files)
    declared: dict[VersionRef, StepDeclarations | None] = {}
    offered: list[Offered] = []
    for output in made:
        produces: tuple[TypeRef, ...] = ()
        if output.step is not None:
            if output.step not in declared:
                try:
                    declared[output.step] = step_version_declarations(context, read, output.step)
                except DmwError:  # a step version that no longer reads: typed by its value
                    declared[output.step] = None
            found = declared[output.step]
            named = (
                None
                if found is None
                else next((item for item in found.outputs if item.name == output.part), None)
            )
            produces = () if named is None else named.produces
        held = stored_type(output.kind).base
        narrowed = tuple(item for item in produces if types.base_of(item.type) is held)
        offered.append(offered_output(narrowed or produces or (TypeRef.of_stored(output.kind),)))
    return tuple(offered)


def prepared_workflow(
    entry: WorkflowListingEntry,
    intent: PrepareIntent,
    types: TypeModel,
    offered: tuple[Offered, ...],
    *,
    bound_roles: frozenset[str] | None = None,
) -> PreparedWorkflow:
    """One Workflow prepared for the intent; `offered`: `intent.made` as the types each may
    be (`offered_outputs`); `bound_roles`: the roles the project assigns at the intent's
    version, which order a part read from the project as a run orders it (Q1 option A;
    `None`: as `WiringFacts.bound_roles`)."""
    exposed = entry.declarations.inputs
    by_name, by_destination = by_name_and_destination(exposed, intent.values)
    step_defaults: dict[str, JsonValue] = {
        f"{key}{DESTINATION_SEPARATOR}{declaration.name}": declaration.default
        for key, declarations in entry.step_declarations.items()
        for declaration in declarations.inputs
        if declaration.default is not None
    }
    plans: tuple[StepPlan, ...] = ()
    carried: tuple[CarriedInput, ...] = ()
    unfit: tuple[DisabledReason, ...] = ()
    item_reads: frozenset[str] = frozenset()
    flat = entry.flat
    if flat is not None:
        values = {
            **by_destination,
            **{item.destination: by_name[item.name] for item in exposed if item.name in by_name},
        }
        facts = WiringFacts(available=intent.available, values=values, bound_roles=bound_roles)
        item_reads = frozenset(
            f"{step.key}{DESTINATION_SEPARATOR}{name}"
            for step in flat.steps
            for name in item_read_inputs(step.definition)
        )

        def plan(facts: WiringFacts) -> tuple[StepPlan, ...]:
            return step_plans(
                flat, entry.step_declarations, entry.workflow_defaults, facts, types=types
            )

        plans = plan(facts)
        if offered:
            carried, unfit = _carried(plans, offered, intent.carried, types)
            if carried:
                plans = plan(replace(facts, carried=_previews(carried, intent)))
    prepared = readiness(
        exposed,
        intent.available,
        by_name,
        step_defaults,
        entry.workflow_defaults,
        types=types,
        carried=_previews(carried, intent),
        item_reads=item_reads,
        bound_roles=bound_roles,
    )
    asked = _asked_at_start(
        plans, frozenset(item.destination for item in exposed), types, bound_roles
    )
    reasons = (
        *_unstartable(entry),
        *prepared.reasons,
        *(() if flat is None else _unbound_undeclared_reads(flat, bound_roles)),
        *unfit,
        *_unknown_destinations(by_destination, plans),
        *(_at_destination(reason, item) for item in asked for reason in _reasons_of(plans, item)),
    )
    return PreparedWorkflow(
        entry=entry,
        readiness=Readiness(inputs=prepared.inputs, reasons=reasons),
        steps=plans,
        asked=asked,
        form_schema=form_schema(prepared.inputs, types, asked),
        carried=carried,
    )


def _unstartable(entry: WorkflowListingEntry) -> tuple[DisabledReason, ...]:
    """Why the Workflow can't start whatever is given: it leaves a required step abstract,
    which only a Workflow nesting it binds (ADR-0043 D1), or its pins do not resolve."""
    if entry.abstract:
        return (DisabledReason(DisabledCode.ABSTRACT_WORKFLOW, None, ()),)
    return () if entry.declarations.resolved else (unresolved(),)


def by_name_and_destination(
    exposed: tuple[WorkflowInputDeclaration, ...], values: Mapping[str, JsonValue]
) -> tuple[dict[str, JsonValue], dict[str, JsonValue]]:
    """This start's values by exposed input name, and by destination for the step inputs
    no exposed input fills. A value given by the destination of an exposed input is that
    input's, so it is checked as that input."""
    exposed_at = {item.destination: item.name for item in exposed}
    by_name: dict[str, JsonValue] = {}
    by_destination: dict[str, JsonValue] = {}
    for key, value in values.items():
        if key in exposed_at:
            by_name[exposed_at[key]] = value
        elif DESTINATION_SEPARATOR in key:
            by_destination[key] = value
        else:
            by_name[key] = value
    return by_name, by_destination


def _carried(
    plans: tuple[StepPlan, ...],
    offered: tuple[Offered, ...],
    chosen: Mapping[str, int],
    types: TypeModel,
) -> tuple[tuple[CarriedInput, ...], tuple[DisabledReason, ...]]:
    """Each input an output made so far can fill, with the output the person chose for it,
    else the newest that fits (F126); and a choice that names an input no output can fill,
    or an output the input does not take, as an `invalid_value` of a carried output."""
    candidates = carry_candidates(plans, offered, types)
    carried = tuple(
        CarriedInput(
            destination=destination,
            output=chosen[destination] if chosen.get(destination) in found else found[0],
            candidates=found,
        )
        for destination, found in candidates.items()
    )
    unfit = tuple(
        DisabledReason(DisabledCode.INVALID_VALUE, destination, (), ValueSource.CARRIED_OUTPUT)
        for destination, output in chosen.items()
        if output not in candidates.get(destination, ())
    )
    return carried, unfit


def _previews(carried: tuple[CarriedInput, ...], intent: PrepareIntent) -> Mapping[str, JsonValue]:
    return MappingProxyType(
        {item.destination: intent.made[item.output].preview for item in carried}
    )


def _asked_at_start(
    plans: tuple[StepPlan, ...],
    exposed: frozenset[str],
    types: TypeModel,
    bound_roles: frozenset[str] | None,
) -> tuple[AskedInput, ...]:
    """The step inputs the start asks for that no exposed input fills: a required one
    nothing fills, a part read through a role the project leaves unbound (threads.md T-3a),
    and one given a value by destination. Context inputs are the Thread's bindings, which
    what the start starts from fills. A part read through an unbound role is required here,
    given or not: the start needs it, so the form never calls it optional (rehearsal of
    14 Dec, w37)."""
    return tuple(
        asked
        for plan in plans
        for item in plan.inputs
        if (
            asked := AskedInput(step_key=plan.key, input=_needed_without_role(item, bound_roles))
        ).destination
        not in exposed
        and not is_context_input(item.declaration, types)
        and (
            (item.source is ValueSource.MISSING and item.declaration.required)
            or item.source is ValueSource.RUN_VALUE
            or any(
                reason.code is DisabledCode.UNBOUND_ROLE and reason.input == item.declaration.name
                for reason in plan.reasons
            )
        )
    )


def _needed_without_role(item: PlannedInput, bound_roles: frozenset[str] | None) -> PlannedInput:
    """`item`, required where the project leaves the role its own reading names unbound."""
    if (
        item.declaration.required
        or unbound_role(ValueSource.PROJECT_ITEM, item.default, bound_roles) is None
    ):
        return item
    return replace(item, declaration=item.declaration.model_copy(update={"required": True}))


def _unbound_undeclared_reads(
    flat: FlatWorkflow, bound_roles: frozenset[str] | None
) -> tuple[DisabledReason, ...]:
    """A role a step's prompt reads that the project leaves unbound, where the step's stored
    inputs leave that part out, so no value of the Run stands in (threads.md T-3a). A part the
    step declares is asked at start instead (`_asked_at_start`)."""
    if bound_roles is None:
        return ()
    found: list[DisabledReason] = []
    for step in flat.steps:
        declared = {read.placeholder for read in item_read_inputs(step.definition).values()}
        for name, read in item_reads(step.definition, frozenset()).items():
            target = read.target
            if read.placeholder in declared or not isinstance(target, RoleItemSelector):
                continue
            if target.role not in bound_roles:
                destination = f"{step.key}{DESTINATION_SEPARATOR}{read.placeholder}"
                accepts = read.declaration(name).accepts
                found.append(DisabledReason(DisabledCode.UNBOUND_ROLE, destination, accepts))
    return tuple(found)


def _reasons_of(plans: tuple[StepPlan, ...], asked: AskedInput) -> tuple[DisabledReason, ...]:
    plan = next(plan for plan in plans if plan.key == asked.step_key)
    return tuple(reason for reason in plan.reasons if reason.input == asked.input.declaration.name)


def _at_destination(reason: DisabledReason, asked: AskedInput) -> DisabledReason:
    """A step's reason about an input the start asks for, naming it by destination."""
    return DisabledReason(reason.code, asked.destination, reason.accepts, reason.source)


def _unknown_destinations(
    values: Mapping[str, JsonValue], plans: tuple[StepPlan, ...]
) -> tuple[DisabledReason, ...]:
    """A value by destination that fills no step input."""
    taken = {
        f"{plan.key}{DESTINATION_SEPARATOR}{item.declaration.name}"
        for plan in plans
        for item in plan.inputs
        if item.source is ValueSource.RUN_VALUE
    }
    return tuple(
        DisabledReason(DisabledCode.UNKNOWN_INPUT, name, ()) for name in values if name not in taken
    )
