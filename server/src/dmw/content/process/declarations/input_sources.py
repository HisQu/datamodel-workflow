"""Where each step input's value comes from, which steps a step waits for, and what it asks
for on their behalf (ADR-0032 D4, D7; Johannes, 27 Oct, point 8; built provisionally,
awaiting acceptance). The one place these rules are written: `prepare` plans a Workflow's
steps with them before a start, a Thread plans its steps with what has run, and a step run
resolves its values by them (`step_values.py`). Pure.

- **Sources**, the most specific first: this run's value; the output of the earlier step
  the input is wired to (`wired_output`), or the part a passed-over review hands on
  (`handed_on`, ADR-0047 D3); an output an earlier Workflow of the Thread made, carried in
  when the Thread switched to this one (`carried_output`, F126); for a binding input, the
  context; while the wired step has not run, that step (`wired_pending`); the Workflow's
  default; the step's default. A wired step that ran and gave nothing leaves the default.
- **Carried** (F126). A switch offers the outputs made so far to the first step's slots
  nothing else fills: no run value, no wire to the Workflow's own steps, no default. Each
  takes the newest output it takes whichever type it turns out to be (`fitting.takes`); the
  person may choose another. A later step's input is asked when it is due (W-7 B).
- **Waiting** for the steps that fill its pending inputs; ready with none, nothing missing.
- **Asked here** (proxied). The required inputs nothing fills of each step a step waits
  for, and of the steps those wait for, recursively, are asked once at the step that waits;
  each value goes to the step that takes it, by destination (`<flat step key>.<input>`). A
  step is visited once, so a cycle ends.
- **A person** gives a required input a run's value fills when no source does, and picks
  the entry an input reads when nothing at hand fills it. A placement needs a person when
  one of its inputs asks one before anything ran, or when a person answers it (Johannes,
  30 Oct 11:35; "Yes", 14:20). A Thread plans with what has run (`WorkflowPlanner`), and
  its runner waits for what a person still gives.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.declarations.fitting import (
    DisabledCode,
    DisabledReason,
    filled,
    is_context_input,
    takes,
    value_fits,
)
from dmw.content.process.declarations.input_types import item_kinds_of, lineages_of
from dmw.content.process.declarations.item_references import (
    picked_reference,
    takes_one_item,
)
from dmw.content.process.declarations.model import DESTINATION_SEPARATOR
from dmw.content.process.declarations.step_axes import KIND_AXES, StepKind
from dmw.content.process.declarations.step_declarations import (
    InputTarget,
    input_target,
    value_inputs,
)
from dmw.content.process.declarations.value_sources import (
    GIVEN_SOURCES,
    ValueSource,
    default_of,
    item_read_default,
)
from dmw.content.process.prompts import PromptContent
from dmw.content.process.steps import AgentStepDefinition
from dmw.content.process.workflows import FORK_POINT_STEP
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_model import TypeLineage, TypeModel
    from dmw.content.process.datatypes.type_refs import GivenType
    from dmw.content.process.declarations.fitting import Offered
    from dmw.content.process.declarations.model import InputDeclaration
    from dmw.content.process.declarations.step_declarations import LlmRequirements, StepDeclarations
    from dmw.content.process.flattening import DefinitionReader, FlatWorkflow
    from dmw.content.process.steps import StepDefinition
    from dmw.content.process.translations import Translation
    from dmw.content.project.item_kinds import ProjectItemKind

type Wire = tuple[str, str]
"""(flat key of the earlier step, its output part)."""

_NO_VALUES: Final[Mapping[str, JsonValue]] = MappingProxyType({})
_AT_HAND: Final = frozenset(
    {ValueSource.RUN_VALUE, ValueSource.WIRED_OUTPUT, ValueSource.HANDED_ON}
)
"""The sources a slot takes before an output carried in by a switch (F126)."""


@dataclass(frozen=True, slots=True)
class WiringFacts:
    """What has happened to a Workflow's steps: nothing before a start (`NOTHING_RAN`), a
    Thread's progress after it."""

    produced: frozenset[Wire] = frozenset()
    """The step parts that have an output."""
    settled: frozenset[str] = frozenset()
    """The flat keys of steps that ran or were skipped: a wire to one of them without an
    output gave nothing."""
    available: tuple[GivenType, ...] = ()
    """What is at hand: what the Thread is bound to, or what a start starts from."""
    values: Mapping[str, JsonValue] = field(default_factory=lambda: MappingProxyType({}))
    """This run's values, by destination."""
    outputs: Mapping[Wire, JsonValue] = field(default_factory=lambda: MappingProxyType({}))
    """What each produced step part gave, as far as the caller shows it (a preview); a
    wired input that takes it is prefilled with it (F56)."""
    carried: Mapping[str, JsonValue] = field(default_factory=lambda: MappingProxyType({}))
    """The inputs an output of an earlier Workflow of the Thread fills, by destination, each
    with what it gave as far as the caller shows it (F126)."""
    handed_on: Mapping[Wire, Wire] = field(default_factory=lambda: MappingProxyType({}))
    """Each passed-over review's result → the part it hands on (`step_needs.handed_on`)."""
    bound_roles: frozenset[str] | None = None
    """The roles the project's bindings assign at the content version (PG-5); `None` while not
    read, which counts a role as assigned."""


NOTHING_RAN: Final = WiringFacts()


@dataclass(frozen=True, slots=True)
class PlannedInput:
    declaration: InputDeclaration
    source: ValueSource
    value: JsonValue
    """The value from its source: a wired output's as `WiringFacts.outputs` shows it; `None`
    from the context, a pending wire, or when missing."""
    default: JsonValue
    """The default that applies without a run value and an output: the Workflow's, else
    the step's."""
    wired_from: Wire | None
    """The earlier step and part it is wired to. With a default source, that step ran and
    gave nothing."""
    takes_value: bool
    """A run's value can fill it: a tool parameter, or a slot a placeholder or a tool input
    reads. A binding takes the Thread's, and a slot only a ranking reads takes an entry."""
    takes_item: bool = False
    """It takes a value and one item version: a version reference picked from the library
    fills it, and the run reads the item it names (F38, `picked_reference`)."""
    lineages: tuple[TypeLineage, ...] = ()
    """Each accepted type's lineage (`input_types.lineages_of`)."""
    item_kinds: tuple[ProjectItemKind, ...] = ()
    """With `takes_item`: the kinds whose versions may fill it (`input_types.item_kinds_of`)."""
    translations: Mapping[str, Translation] | None = None
    """The step's translations, whose input this is: its label in a language
    (`translations.translated_label`)."""
    takes_output: bool = False
    """An output can fill it: an input slot (W-4), which a wire fills within the Workflow and
    a carried output across a switch (F126). A binding takes the Thread's, a tool parameter a
    value."""
    asks_person: bool = False
    """With this plan's facts, a person gives it: it is required, a run's value fills it, and
    nothing else does (`_asks_person`)."""
    asks_entry: bool = False
    """With this plan's facts, a person picks the entry it reads: it takes a corpus entry, not
    a value, and nothing fills it, as the Thread works on none (`_reads_entry`)."""


@dataclass(frozen=True, slots=True)
class AskedInput:
    """A required input of a step this one waits for, asked here (proxied)."""

    step_key: str
    input: PlannedInput

    @property
    def destination(self) -> str:
        return f"{self.step_key}{DESTINATION_SEPARATOR}{self.input.declaration.name}"


@dataclass(frozen=True, slots=True)
class StepPlan:
    key: str
    name: str
    step_kind: StepKind
    inputs: tuple[PlannedInput, ...]
    waits_for: tuple[str, ...]
    """The flat keys of the earlier steps that fill its pending inputs, in order."""
    reasons: tuple[DisabledReason, ...]
    """Why it cannot run, apart from waiting: a required input with no value, a value that
    does not fit."""
    asked: tuple[AskedInput, ...] = ()
    """The required inputs nothing fills of the steps it waits for, recursively."""
    prompt: str | None = None
    """An agent step's prewritten prompt, as its pinned prompt version holds it, when the
    caller read it (F56: what has a value is shown)."""
    llm_requirements: LlmRequirements | None = None
    """An agent step's LLM route slot and what the route must meet (F106); `None` for a
    human or tool step."""
    person_inputs: tuple[str, ...] = ()
    """The placement's inputs a person gives, by its wires and defaults alone: those that
    ask a person before anything ran and without this run's values. Whatever the plan's
    facts, so a step keeps its kind while a run fills it (Johannes, 30 Oct)."""
    uses_llm: bool | None = None
    """An LLM carries out part of the step (`StepDeclarations.uses_llm`); `None` while its
    tool doesn't resolve."""

    @property
    def ready(self) -> bool:
        return not self.waits_for and not self.reasons

    @property
    def needs_person(self) -> bool:
        """A person gives one of its inputs, or answers it: a person step asks for a
        response and a talk step for a request, whatever their inputs (Johannes, 30 Oct:
        "any step that takes an open Input … is a human step")."""
        return bool(self.person_inputs) or KIND_AXES[self.step_kind].needs_person is True


def step_plans(
    flat: FlatWorkflow,
    declarations: Mapping[str, StepDeclarations],
    workflow_defaults: Mapping[str, JsonValue],
    facts: WiringFacts,
    *,
    types: TypeModel,
) -> tuple[StepPlan, ...]:
    """Every flat step's plan, in order. `declarations`: each step's by flat key;
    `workflow_defaults`: the Workflow's default by destination
    (`workflow_defaults_by_destination`); `types`: the closure's type model."""
    own: dict[str, StepPlan] = {}
    for step in flat.steps:
        found = declarations.get(step.key)
        own[step.key] = plan_step(
            step.key,
            step.definition,
            () if found is None else found.inputs,
            wires=step.input_bindings,
            facts=facts,
            values=at_step(facts.values, step.key),
            workflow_defaults=at_step(workflow_defaults, step.key),
            carried=at_step(facts.carried, step.key),
            types=types,
        )
        if found is not None:
            own[step.key] = replace(
                own[step.key], llm_requirements=found.llm_requirements, uses_llm=found.uses_llm
            )
    return tuple(replace(plan, asked=_asked(plan, own, types)) for plan in own.values())


@dataclass(frozen=True, slots=True)
class WorkflowPlanner:
    """What a Workflow version's steps are planned from, read once, as a version never
    changes (W-5): its flat steps, each one's declarations by flat key, its defaults by
    destination and the closure's type model. A Thread keeps it with its outline and plans
    its steps with what has run."""

    flat: FlatWorkflow
    declarations: Mapping[str, StepDeclarations]
    workflow_defaults: Mapping[str, JsonValue]
    types: TypeModel

    def plans(self, facts: WiringFacts) -> tuple[StepPlan, ...]:
        """Every flat step's plan with `facts` (`step_plans`)."""
        return step_plans(
            self.flat, self.declarations, self.workflow_defaults, facts, types=self.types
        )


def with_prompts(
    plans: tuple[StepPlan, ...], flat: FlatWorkflow, read: DefinitionReader
) -> tuple[StepPlan, ...]:
    """The plans with each agent step's prewritten prompt, read from its pinned version; a
    prompt that does not read stays `None`."""
    prompts: dict[str, str] = {}
    for step in flat.steps:
        if isinstance(step.definition, AgentStepDefinition):
            content = read(VersionRef.parse(step.definition.prompt))
            if isinstance(content, PromptContent):
                prompts[step.key] = content.text
    return tuple(replace(plan, prompt=prompts.get(plan.key)) for plan in plans)


def plan_step(  # noqa: PLR0913 - one step, then what fills its inputs by keyword
    key: str,
    definition: StepDefinition,
    inputs: tuple[InputDeclaration, ...],
    *,
    wires: Mapping[str, Wire],
    facts: WiringFacts,
    values: Mapping[str, JsonValue],
    workflow_defaults: Mapping[str, JsonValue],
    carried: Mapping[str, JsonValue] = _NO_VALUES,
    types: TypeModel,
) -> StepPlan:
    """One step's inputs and their sources. `values`, `workflow_defaults` and `carried` by
    the step's input name; `facts` for the wires and the context; `types`, the closure's type
    model."""
    takes_values = value_inputs(definition)
    planned: list[PlannedInput] = []
    person_inputs: list[str] = []
    waits_for: list[str] = []
    reasons: list[DisabledReason] = []
    for declaration in inputs:
        target = input_target(definition, declaration, types)
        name = declaration.name
        wire = wires.get(name) if target is InputTarget.SLOT else None
        default_source, default = (
            item_read_default(
                workflow_defaults.get(name),
                declaration.default,
                bound_roles=facts.bound_roles,
            )
            if target is InputTarget.ITEM_READ
            else default_of(workflow_defaults.get(name), declaration.default)
        )
        # A slot only a ranking reads takes an entry or a wire, never a value (W-4); a
        # binding takes the Thread's.
        takes = target in _VALUE_TARGETS or (target is InputTarget.SLOT and name in takes_values)
        source, value = _source(declaration, target, wire, facts, values, takes=takes, types=types)
        # A carried output fills a slot that no run value or produced wire fills, the order
        # a run reads them in (`turn_inputs.wired_or_carried`).
        if target is InputTarget.SLOT and name in carried and source not in _AT_HAND:
            source, value = ValueSource.CARRIED_OUTPUT, carried[name]
        if source is ValueSource.MISSING and takes:
            source, value = default_source, default
        # The placement's own answer: the same sources, as if nothing had run and no value
        # was given (`NOTHING_RAN`), so a step keeps its kind while a run fills it.
        unrun, _ = _source(
            declaration, target, wire, NOTHING_RAN, _NO_VALUES, takes=takes, types=types
        )
        if unrun is ValueSource.MISSING and takes:
            unrun = default_source
        if _asks_person(declaration, unrun, takes=takes):
            person_inputs.append(name)
        planned.append(
            PlannedInput(
                declaration,
                source,
                value,
                default,
                wire,
                takes_value=takes,
                takes_item=takes and takes_one_item(declaration, types),
                lineages=lineages_of(declaration, types),
                item_kinds=item_kinds_of(declaration, types) if takes else (),
                translations=definition.translations,
                takes_output=target is InputTarget.SLOT,
                asks_person=_asks_person(declaration, source, takes=takes),
                asks_entry=source is ValueSource.MISSING
                and not takes
                and _reads_entry(declaration, types),
            )
        )
        if source is ValueSource.WIRED_PENDING and wire is not None and wire[0] not in waits_for:
            waits_for.append(wire[0])
        reason = input_reason(declaration, source, value, types)
        if reason is not None:
            reasons.append(reason)
    return StepPlan(
        key=key,
        name=definition.name,
        step_kind=definition.kind,
        inputs=tuple(planned),
        waits_for=tuple(waits_for),
        reasons=tuple(reasons),
        person_inputs=tuple(person_inputs),
    )


_VALUE_TARGETS: Final = frozenset({InputTarget.PARAMETER, InputTarget.ITEM_READ})
"""The targets a run's value always fills; a slot only where a placeholder reads it."""


def _asks_person(declaration: InputDeclaration, source: ValueSource, *, takes: bool) -> bool:
    """A person gives the input: it is required, a run's value fills it, and no source does.
    A binding takes the Thread's and a slot only a ranking reads takes an entry, so neither
    asks a person; a default of `false`, `0` or `""` is a value."""
    return source is ValueSource.MISSING and takes and declaration.required


def _reads_entry(declaration: InputDeclaration, types: TypeModel) -> bool:
    """It accepts an entry of a corpus: a document, a segment, or a class that extends one."""
    return any(
        types.is_a(accepted.type, BaseType.CORPUS_ENTRY.value) for accepted in declaration.accepts
    )


def _source(  # noqa: PLR0913 - one input and everything that may fill it
    declaration: InputDeclaration,
    target: InputTarget,
    wire: Wire | None,
    facts: WiringFacts,
    values: Mapping[str, JsonValue],
    *,
    takes: bool,
    types: TypeModel,
) -> tuple[ValueSource, JsonValue]:
    """Where the value comes from before the defaults; `missing` lets a default apply."""
    if takes and declaration.name in values:
        return ValueSource.RUN_VALUE, values[declaration.name]
    if wire is not None and wire in facts.produced:
        return ValueSource.WIRED_OUTPUT, facts.outputs.get(wire)
    if wire is not None and (wire := facts.handed_on.get(wire, wire)) in facts.produced:
        return ValueSource.HANDED_ON, facts.outputs.get(wire)
    if target is InputTarget.BINDING:
        found = filled(facts.available, declaration, types)
        return (ValueSource.CONTEXT if found else ValueSource.MISSING), None
    if wire is not None and wire[0] != FORK_POINT_STEP and wire[0] not in facts.settled:
        return ValueSource.WIRED_PENDING, None
    return ValueSource.MISSING, None


def input_reason(
    declaration: InputDeclaration, source: ValueSource, value: JsonValue, types: TypeModel
) -> DisabledReason | None:
    """Why an input keeps its step, or its Workflow's start, from running: a value given or
    defaulted that doesn't fit, unless it picks an item version (F38), or a required input
    that has none."""
    if (
        source in GIVEN_SOURCES
        and not value_fits(declaration, value, types)
        and picked_reference(declaration, value, types) is None
    ):
        return DisabledReason(
            DisabledCode.INVALID_VALUE, declaration.name, declaration.accepts, source
        )
    if source is ValueSource.MISSING and declaration.required:
        code = (
            DisabledCode.MISSING_CONTEXT
            if is_context_input(declaration, types)
            else DisabledCode.MISSING_INPUT
        )
        return DisabledReason(code, declaration.name, declaration.accepts)
    return None


def _asked(
    plan: StepPlan, plans: Mapping[str, StepPlan], types: TypeModel
) -> tuple[AskedInput, ...]:
    """The required inputs with no value of the steps `plan` waits for, and of the steps
    those wait for, in the order they are reached. Context inputs are the Thread's, so
    they are not asked at a step."""
    asked: list[AskedInput] = []
    seen = {plan.key}
    queue = list(plan.waits_for)
    while queue:
        key = queue.pop(0)
        if key in seen:
            continue
        seen.add(key)
        producer = plans.get(key)
        if producer is None:
            continue
        asked.extend(
            AskedInput(step_key=key, input=item)
            for item in producer.inputs
            if item.source is ValueSource.MISSING
            and item.declaration.required
            and not is_context_input(item.declaration, types)
        )
        queue.extend(producer.waits_for)
    return tuple(asked)


def carry_candidates(
    plans: tuple[StepPlan, ...], offered: Sequence[Offered], types: TypeModel
) -> Mapping[str, tuple[int, ...]]:
    """For each input of the first step an output made earlier in the Thread can fill, by
    destination: the indexes of the `offered` outputs (oldest first) it takes, newest first
    (F126). Such an input is a slot nothing else fills, planned before anything is carried:
    no run value, no wire to the Workflow's own steps, no default. The Workflow begins with
    what was made, as a start begins with its documents; a later step's input is asked when
    it is due (W-7 B), since a type alone, such as text, doesn't say which output it means."""
    candidates: dict[str, tuple[int, ...]] = {}
    for plan in plans[:1]:
        for item in plan.inputs:
            if not item.takes_output or item.source is not ValueSource.MISSING:
                continue
            found = tuple(
                index
                for index in reversed(range(len(offered)))
                if takes(offered[index], item.declaration, types)
            )
            if found:
                candidates[f"{plan.key}{DESTINATION_SEPARATOR}{item.declaration.name}"] = found
    return MappingProxyType(candidates)


def at_step(by_destination: Mapping[str, JsonValue], step_key: str) -> Mapping[str, JsonValue]:
    """The entries for one flat step's inputs, by input name. A flat key may hold dots, so
    the input is what follows the step's own key and holds none."""
    prefix = f"{step_key}{DESTINATION_SEPARATOR}"
    return MappingProxyType(
        {
            destination.removeprefix(prefix): value
            for destination, value in by_destination.items()
            if destination.startswith(prefix)
            and DESTINATION_SEPARATOR not in destination.removeprefix(prefix)
        }
    )


def as_destinations(step_key: str, by_name: Mapping[str, JsonValue]) -> Mapping[str, JsonValue]:
    """One flat step's entries by destination: `at_step` the other way round."""
    return MappingProxyType(
        {f"{step_key}{DESTINATION_SEPARATOR}{name}": value for name, value in by_name.items()}
    )
