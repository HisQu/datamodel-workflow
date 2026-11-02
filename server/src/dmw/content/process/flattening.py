"""Flattening a Workflow version into one sequence of steps (processes.md P-13, ADR-0043 D5;
the abstract steps built provisionally, awaiting acceptance). Pure but for the definition
reads it is given.

Sub-workflows are replaced by their steps in place; inner keys become
`<outer key>.<inner key>`, recursively. A binding to a sub-workflow's export becomes a
binding to the inner step and part it exports. A step's effective role is `input` when it
or any sub-workflow around it is an input. The plan is a function of the pinned versions
only, so it is the same every time (invariant 6) and nothing new is stored.

Abstract steps (E1): a Workflow that nests one binds it in its `SubWorkflowUse`; a bound
step becomes one flat step at the abstract step's key, a bound Workflow a nested group
there. A parent wires a child's open inputs from its own earlier steps. Every wire is
resolved in the Workflow whose file holds it and carried down by its absolute destination
(`<flat key>.<input>`); a parent fills only what its parts leave open, and every wire it
writes must be taken. An unbound optional abstract step is absent: no flat step, and what
reads it is dropped where it is optional and refused where it is required.

Also here: a step's output parts and their kinds (W-6), which need the pinned tool for a
tool step.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Annotated, Final

from pydantic import StringConstraints

from dmw.content.process.declarations.model import DESTINATION_SEPARATOR
from dmw.content.process.steps import OutputPartName, StepContent
from dmw.content.process.talk_steps import TalkStepDefinition
from dmw.content.process.tool_steps import BuiltinToolRef, ToolStepDefinition
from dmw.content.process.tools import ToolContent
from dmw.content.process.workflow_outcomes import ChoiceMade
from dmw.content.process.workflows import (
    FORK_POINT_STEP,
    AbstractStepUse,
    StepUse,
    SubWorkflowUse,
    WorkflowContent,
    WorkflowRole,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from pydantic import JsonValue

    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.steps import StepDefinition
    from dmw.content.process.tools import ToolInterface
    from dmw.content.process.value_kinds import ValueKind
    from dmw.content.process.workflow_outcomes import OutcomeCondition
    from dmw.content.process.workflows import InputBinding, StepStart

KEY_SEPARATOR: Final = "."
FLAT_STEP_KEY_PATTERN: Final = r"^[a-z][a-z0-9_]{0,62}(\.[a-z][a-z0-9_]{0,62}){0,7}$"
FlatStepKey = Annotated[str, StringConstraints(pattern=FLAT_STEP_KEY_PATTERN)]
"""A step's key in the flattened Workflow, `<outer key>.<inner key>` inside sub-workflows, as
every module that records a step's run names it."""

type DefinitionReader = Callable[[VersionRef], ProcessContent | None]
"""The definition a pinned reference names, or `None` if there is none."""
type PartKinds = Mapping[str, frozenset[ValueKind]]
"""A step's output parts, each with the value kinds it may hold (W-6)."""
type FlatSource = tuple[str, str]
"""(flat key, part) of an earlier flat step, or (`FORK_POINT_STEP`, part)."""


@dataclass(frozen=True, slots=True)
class BindingSite:
    """Where a wire is written, so a problem points at its file (AU-6)."""

    within: str
    """Flat key of the Workflow use whose file holds the binding; "" for the flattened one."""
    path: str
    """Where in that file: `steps.3.definitions.produce.input_bindings.slice`."""

    def described(self) -> str:
        return self.path if not self.within else f"'{self.within}' at {self.path}"


@dataclass(frozen=True, slots=True)
class AbstractOrigin:
    """The abstract step a flat step fills."""

    workflow: VersionRef
    """The Workflow version that places the abstract step."""
    key: str
    """Its key there."""


@dataclass(frozen=True, slots=True)
class FlatStep:
    key: str
    """`<outer key>.<inner key>` inside sub-workflows."""
    step: VersionRef
    definition: StepDefinition
    role: WorkflowRole
    start: StepStart
    input_bindings: Mapping[str, FlatSource]
    """Input slot → (flat key of an earlier step, its part)."""
    enclosing: tuple[str, ...]
    """The flat keys of the sub-workflow uses around it, outermost first."""
    abstract: AbstractOrigin | None = None
    """For a step that fills an abstract step: which one. The view and the graph use it."""
    binding_sites: Mapping[str, BindingSite] = field(default_factory=lambda: MappingProxyType({}))
    """For each input binding: where it is written."""


@dataclass(frozen=True, slots=True)
class ResolvedOutcome:
    """An outcome condition with the flat step and part it reads (ADR-0043 D7)."""

    condition: OutcomeCondition
    """As the Workflow declares it; what reports show."""
    step: str
    """The flat step whose recorded output it reads."""
    part: str
    """That step's part: the export's inner part, or `choice` for a step's choice."""


@dataclass(frozen=True, slots=True)
class FlatTree:
    """A Workflow's steps as one sequence, whether it is saved or a draft."""

    steps: tuple[FlatStep, ...]
    exports: Mapping[str, FlatSource]
    """Export name → (flat key, part); an export of an absent part is left out."""
    sub_workflows: Mapping[str, VersionRef]
    """Flat key of each sub-workflow use, and of each abstract step bound to a Workflow →
    the Workflow version it runs."""
    resolved_outcomes: tuple[ResolvedOutcome, ...] | None
    """What a run must show (W-22), each with the flat step it reads. `None`: the Workflow
    declares none."""
    export_sources: tuple[tuple[BindingSite, FlatSource], ...] = field(default=(), kw_only=True)
    """Every present export of every Workflow of the tree, where it is written and the flat
    step and part it reads, so its validation checks that part exists (ADR-0043 D4)."""

    def step(self, key: str) -> FlatStep | None:
        return next((step for step in self.steps if step.key == key), None)


@dataclass(frozen=True, slots=True)
class FlatWorkflow(FlatTree):
    workflow: VersionRef

    def placement(self, step: FlatStep) -> tuple[VersionRef, str]:
        """The Workflow version that places `step` itself, and its key there: this Workflow
        for a top-level step, else the innermost sub-workflow around it (`dmwp:WorkflowStep`);
        a filled abstract step's is the skeleton that places it."""
        if not step.enclosing:
            return self.workflow, step.key
        around = step.enclosing[-1]
        return self.sub_workflows[around], step.key.removeprefix(f"{around}{KEY_SEPARATOR}")


def flatten_workflow(
    reference: VersionRef, read: DefinitionReader, *, maximum_depth: int
) -> FlatWorkflow:
    """The pinned tree as one sequence; `DEFINITION_INVALID` if a pin does not resolve, a
    binding names no export, a wire is left over or collides, a required abstract step is
    unbound, or the tree is deeper than `maximum_depth`."""
    tree = _flatten(_read_workflow(reference, read), reference, read, maximum_depth)
    return FlatWorkflow(
        workflow=reference,
        steps=tree.steps,
        exports=tree.exports,
        sub_workflows=tree.sub_workflows,
        resolved_outcomes=tree.resolved_outcomes,
        export_sources=tree.export_sources,
    )


def flatten_draft(
    content: WorkflowContent,
    read: DefinitionReader,
    *,
    maximum_depth: int,
    leave_open: bool = False,
) -> FlatTree:
    """`flatten_workflow` for a Workflow not saved yet, as its validation reads it.
    `leave_open`: its own abstract steps stay open, bound or not, and what reads them is
    left unwired, so the uses of an abstract Workflow are checked on their own (D4)."""
    return _flatten(content, None, read, maximum_depth, leave_open=leave_open)


class Absent:
    """A part of an absent placement: an unbound optional abstract step."""

    __slots__ = ()


class _Open(Absent):
    """A part of the validated draft's own abstract step, which a Workflow nesting it binds."""

    __slots__ = ()


ABSENT: Final = Absent()
_OPEN: Final = _Open()

type _Source = FlatSource | Absent
type _Produced = Mapping[str, _Source] | Absent | None
"""What a key at one level gives: `None` a step's own parts, a sub-workflow's exports, or
`ABSENT`."""


@dataclass(frozen=True, slots=True)
class _Wire:
    source: _Source
    site: BindingSite


@dataclass(frozen=True, slots=True)
class _Binding:
    """A definition binding, its wires already resolved where it is written."""

    definition: VersionRef
    wires: Mapping[str, _Wire]
    site: BindingSite


@dataclass(frozen=True, slots=True)
class _Place:
    """Where a placement sits: its index in its Workflow's steps, its flat key, its effective
    role and the depth of the Workflow that places it."""

    index: int
    key: str
    role: WorkflowRole
    depth: int


@dataclass(slots=True)
class _Walk:
    read: DefinitionReader
    maximum_depth: int
    leave_open: bool = False
    """The flattened Workflow's own abstract steps stay open (`flatten_draft`)."""
    steps: list[FlatStep] = field(default_factory=list)
    sub_workflows: dict[str, VersionRef] = field(default_factory=dict)
    incoming: dict[str, _Wire] = field(default_factory=dict)
    """Absolute destination → the wire a Workflow around it writes."""
    consumed: set[str] = field(default_factory=set)
    absent: list[str] = field(default_factory=list)
    nested: list[tuple[str, WorkflowContent]] = field(default_factory=list)
    """Each Workflow of the tree with its prefix, for its declared inputs."""
    export_sources: list[tuple[BindingSite, FlatSource]] = field(default_factory=list)

    def add_incoming(self, destination: str, wire: _Wire) -> None:
        earlier = self.incoming.get(destination)
        if earlier is not None:
            msg = (
                f"'{destination}' is wired twice: at {earlier.site.described()} and at "
                f"{wire.site.described()}."
            )
            raise _invalid(msg, wire.site)
        self.incoming[destination] = wire


def _flatten(
    content: WorkflowContent,
    reference: VersionRef | None,
    read: DefinitionReader,
    depth: int,
    *,
    leave_open: bool = False,
) -> FlatTree:
    walk = _Walk(read=read, maximum_depth=depth, leave_open=leave_open)
    level = _Level(walk, content, reference, within="", role=WorkflowRole.MAIN, enclosing=())
    exports = level.flatten(depth=0, bound={})
    _refuse_leftovers(walk)
    return FlatTree(
        steps=tuple(walk.steps),
        exports=MappingProxyType(
            {name: source for name, source in exports.items() if not isinstance(source, Absent)}
        ),
        sub_workflows=MappingProxyType(walk.sub_workflows),
        resolved_outcomes=level.outcomes(),
        export_sources=tuple(walk.export_sources),
    )


def _read_workflow(
    reference: VersionRef, read: DefinitionReader, site: BindingSite | None = None
) -> WorkflowContent:
    workflow = read(reference)
    if not isinstance(workflow, WorkflowContent):
        msg = f"'{reference}' is no Workflow version."
        raise _invalid(msg, site)
    return workflow


@dataclass(slots=True)
class _Level:
    """One Workflow of the tree, flattened in its place."""

    walk: _Walk
    workflow: WorkflowContent
    reference: VersionRef | None
    within: str
    role: WorkflowRole
    enclosing: tuple[str, ...]
    produced: dict[str, _Produced] = field(default_factory=dict)

    @property
    def prefix(self) -> str:
        return f"{self.within}{KEY_SEPARATOR}" if self.within else ""

    def site(self, path: str) -> BindingSite:
        return BindingSite(within=self.within, path=path)

    def flatten(self, *, depth: int, bound: Mapping[str, _Binding]) -> dict[str, _Source]:
        self.walk.nested.append((self.prefix, self.workflow))
        placed = {step.key for step in self.workflow.steps if isinstance(step, AbstractStepUse)}
        for key, binding in bound.items():
            if key not in placed:
                msg = f"'{self.within}' places no abstract step '{key}'."
                raise _invalid(msg, binding.site)
        for index, use in enumerate(self.workflow.steps):
            role = WorkflowRole.INPUT if WorkflowRole.INPUT in {self.role, use.role} else use.role
            place = _Place(index=index, key=f"{self.prefix}{use.key}", role=role, depth=depth)
            match use:
                case StepUse():
                    reference = VersionRef.parse(use.step)
                    content = _read_step(reference, self.walk.read)
                    if content is None:
                        msg = f"'{reference}' of step '{place.key}' is no step version."
                        raise _invalid(msg, self.site(f"steps.{index}.step"))
                    own = self._wires(use.input_bindings, f"steps.{index}.input_bindings")
                    self._step(place, reference, content, use.start, own)
                    self.produced[use.key] = None
                case SubWorkflowUse():
                    self.produced[use.key] = self._sub_workflow(use, place)
                case AbstractStepUse():
                    self.produced[use.key] = self._abstract(use, place, bound.get(use.key))
        exports: dict[str, _Source] = {}
        for name, export in self.workflow.exports.items():
            exports[name] = source = self._resolve(export, self.site(f"exports.{name}"))
            if not isinstance(source, Absent):
                self.walk.export_sources.append((self.site(f"exports.{name}.part"), source))
        return exports

    def outcomes(self) -> tuple[ResolvedOutcome, ...] | None:
        """The flattened Workflow's outcome conditions, each read at its flat step."""
        conditions = self.workflow.outcome_conditions
        if conditions is None:
            return None
        resolved: list[ResolvedOutcome] = []
        for index, condition in enumerate(conditions):
            part = condition.part or (
                OutputPartName.CHOICE.value if isinstance(condition, ChoiceMade) else None
            )
            if part is None:  # pragma: no cover - every condition names its part
                msg = f"Outcome condition {index} names no part."
                raise _invalid(msg)
            at = self.site(f"outcome_conditions.{index}")
            source = self._resolve_part(condition.step, part, at)
            if isinstance(source, Absent):
                msg = f"Outcome condition {index} reads '{condition.step}', which is absent."
                raise _invalid(msg, at)
            resolved.append(ResolvedOutcome(condition=condition, step=source[0], part=source[1]))
        return tuple(resolved)

    def _wires(self, bindings: Mapping[str, InputBinding] | None, at: str) -> dict[str, _Wire]:
        return {
            name: _Wire(
                self._resolve(binding, self.site(f"{at}.{name}")), self.site(f"{at}.{name}")
            )
            for name, binding in (bindings or {}).items()
        }

    def _resolve(self, binding: InputBinding, site: BindingSite) -> _Source:
        """A wire in this Workflow's scope (D5.1)."""
        if binding.from_step == FORK_POINT_STEP:
            return (FORK_POINT_STEP, binding.part)  # one fork point per Thread, at every level
        if binding.from_step not in self.produced:
            msg = f"'{self.prefix}{binding.from_step}' is not an earlier step."
            raise _invalid(msg, site)
        part_site = BindingSite(within=site.within, path=f"{site.path}.part")
        return self._resolve_part(binding.from_step, binding.part, part_site)

    def _resolve_part(self, key: str, part: str, site: BindingSite | None = None) -> _Source:
        produced = self.produced[key]
        if produced is None:
            return (f"{self.prefix}{key}", part)
        if isinstance(produced, Absent):
            return produced
        if part not in produced:
            msg = f"Sub-workflow '{self.prefix}{key}' exports no '{part}'."
            raise _invalid(msg, site)
        return produced[part]

    def _step(  # noqa: PLR0913 - one flat step and where its wires come from
        self,
        place: _Place,
        reference: VersionRef,
        content: StepContent,
        start: StepStart,
        own: Mapping[str, _Wire],
        *,
        abstract: AbstractOrigin | None = None,
    ) -> None:
        """`own`: the wires the placement holds. A filled abstract step's are new wiring, so
        each must name a slot (B-4), as every wire from around it must; a step use's own are
        checked by its Workflow's rules, as before. A wire from an absent part is dropped
        before that: a bound definition need not take what is not there."""
        flat_key = place.key
        definition = content.definition
        slots = definition.slots()
        wires = dict(own)
        for name, wire in own.items():
            destination = f"{flat_key}{DESTINATION_SEPARATOR}{name}"
            if destination in self.walk.incoming:
                rewired = self.walk.incoming[destination].site
                msg = f"'{destination}' is wired by its part already: {rewired.described()}."
                raise _invalid(msg, rewired)
            if abstract is not None and name not in slots and not isinstance(wire.source, Absent):
                raise _not_a_slot(destination, wire.site)
        for destination, wire in self.walk.incoming.items():
            step_key, _, name = destination.rpartition(DESTINATION_SEPARATOR)
            if step_key != flat_key:
                continue
            if name not in slots and not isinstance(wire.source, Absent):
                raise _not_a_slot(destination, wire.site)
            wires[name] = wire
            self.walk.consumed.add(destination)
        present: dict[str, FlatSource] = {}
        sites: dict[str, BindingSite] = {}
        for name, wire in wires.items():
            if isinstance(wire.source, _Open):
                continue  # what fills it is bound by a Workflow that nests this one
            if isinstance(wire.source, Absent):
                slot = slots.get(name)
                if slot is not None and slot.required:
                    msg = (
                        f"Required input '{name}' of '{flat_key}' reads a part that is absent "
                        f"(at {wire.site.described()})."
                    )
                    raise _invalid(msg, wire.site)
                continue  # an optional input of an absent part is simply unwired
            present[name] = wire.source
            sites[name] = wire.site
        self.walk.steps.append(
            FlatStep(
                key=flat_key,
                step=reference,
                definition=definition,
                role=place.role,
                start=start,
                input_bindings=MappingProxyType(present),
                enclosing=self.enclosing,
                abstract=abstract,
                binding_sites=MappingProxyType(sites),
            )
        )

    def _sub_workflow(self, use: SubWorkflowUse, place: _Place) -> Mapping[str, _Source]:
        reference = VersionRef.parse(use.workflow)
        child = _read_workflow(
            reference, self.walk.read, self.site(f"steps.{place.index}.workflow")
        )
        at = f"steps.{place.index}"
        wires = self._wires(use.input_bindings, f"{at}.input_bindings")
        bound = {
            key: _Binding(
                definition=VersionRef.parse(binding.definition),
                wires=self._wires(binding.input_bindings, f"{at}.definitions.{key}.input_bindings"),
                site=self.site(f"{at}.definitions.{key}"),
            )
            for key, binding in (use.definitions or {}).items()
        }
        return self._nest(child, reference, place, wires, bound)

    def _nest(
        self,
        child: WorkflowContent,
        reference: VersionRef,
        place: _Place,
        wires: Mapping[str, _Wire],
        bound: Mapping[str, _Binding],
    ) -> Mapping[str, _Source]:
        """A Workflow at the place, one level deeper: each wire by its stored declared input
        becomes an incoming wire at that input's destination (D5.3)."""
        flat_key = place.key
        if place.depth + 1 > self.walk.maximum_depth:
            msg = f"Sub-workflow '{flat_key}' is deeper than {self.walk.maximum_depth} levels."
            at = self.site(f"steps.{place.index}")
            raise _invalid(msg, at, setting="content.maximum_workflow_depth")
        stored = {declaration.name: declaration for declaration in child.declared_inputs or ()}
        # A wire from further out to an abstract step bound to this Workflow names one of
        # its inputs, as a wire written at the binding does.
        passed = {
            destination.rpartition(DESTINATION_SEPARATOR)[2]: self.walk.incoming.pop(destination)
            for destination in list(self.walk.incoming)
            if destination.rpartition(DESTINATION_SEPARATOR)[0] == flat_key
        }
        for name, wire in (*wires.items(), *passed.items()):
            declaration = stored.get(name)
            if declaration is None:
                msg = f"'{flat_key}' stores no declared input '{name}' to wire."
                raise _invalid(msg, wire.site)
            destination = f"{flat_key}{KEY_SEPARATOR}{declaration.destination}"
            self.walk.add_incoming(destination, wire)
        self.walk.sub_workflows[flat_key] = reference
        level = _Level(
            self.walk,
            child,
            reference,
            within=flat_key,
            role=place.role,
            enclosing=(*self.enclosing, flat_key),
        )
        return level.flatten(depth=place.depth + 1, bound=bound)

    def _abstract(self, use: AbstractStepUse, place: _Place, binding: _Binding | None) -> _Produced:
        flat_key = place.key
        own = self._wires(use.input_bindings, f"steps.{place.index}.input_bindings")
        if self.walk.leave_open and not self.within:
            return _OPEN
        if binding is None:
            if use.required:
                msg = f"Abstract step '{use.key}' of '{self.workflow.name}' is not bound."
                raise _invalid(msg, self.site(f"steps.{place.index}"))
            self.walk.absent.append(flat_key)
            return ABSENT
        for name, wire in binding.wires.items():
            if name in own:
                msg = (
                    f"Input '{name}' of '{flat_key}' is wired by the abstract step already, so "
                    f"{wire.site.described()} rewires it."
                )
                raise _invalid(msg, wire.site)
        wires = {**own, **binding.wires}
        content = self.walk.read(binding.definition)
        if isinstance(content, StepContent):
            if isinstance(content.definition, TalkStepDefinition):
                msg = "A talk step is offered by a review step, never bound to an abstract step."
                raise _invalid(msg, binding.site)
            if self.reference is None:  # pragma: no cover - a draft's own steps are never bound
                msg = "An abstract step of a draft is bound."
                raise _invalid(msg, binding.site)
            origin = AbstractOrigin(workflow=self.reference, key=use.key)
            self._step(place, binding.definition, content, use.start, wires, abstract=origin)
            return None
        if isinstance(content, WorkflowContent):
            if content.is_abstract:
                msg = (
                    f"'{binding.definition}' leaves a required step abstract, so it can't fill one."
                )
                raise _invalid(msg, binding.site)
            return self._nest(content, binding.definition, place, wires, {})
        msg = f"'{binding.definition}' bound to '{flat_key}' is no step or Workflow version."
        raise _invalid(msg, binding.site)


def _read_step(reference: VersionRef, read: DefinitionReader) -> StepContent | None:
    content = read(reference)
    return content if isinstance(content, StepContent) else None


def _refuse_leftovers(walk: _Walk) -> None:
    """Every wire a Workflow writes is taken (D5.7), and no stored declared input names an
    absent placement (D5.6)."""
    for destination, wire in walk.incoming.items():
        if destination not in walk.consumed:
            msg = f"The wire to '{destination}' at {wire.site.described()} fills no step input."
            raise _invalid(msg, wire.site)
    if not walk.absent:
        return
    for prefix, workflow in walk.nested:
        for index, declaration in enumerate(workflow.declared_inputs or ()):
            step = f"{prefix}{declaration.destination_step}"
            if any(step == key or step.startswith(f"{key}{KEY_SEPARATOR}") for key in walk.absent):
                msg = f"Declared input '{declaration.name}' fills '{step}', which is absent."
                raise _invalid(
                    msg, BindingSite(prefix.rstrip(KEY_SEPARATOR), f"declared_inputs.{index}")
                )


def _not_a_slot(destination: str, site: BindingSite) -> DmwError:
    msg = (
        f"'{destination}' is no input slot, so no wire fills it (at {site.described()}): a "
        "parameter takes a value or a default, a binding the Thread's context."
    )
    return _invalid(msg, site)


def step_part_kinds(
    definition: StepDefinition, read: DefinitionReader, catalogue: StepCatalogue
) -> PartKinds | None:
    """A step's output parts and the kinds each may hold; `None` if its tool does not
    resolve."""
    if not isinstance(definition, ToolStepDefinition):
        return definition.output_part_kinds()
    interface = tool_interface(definition, read, catalogue)
    if interface is None:
        return None
    return definition.output_part_kinds_for(interface.outputs)


def tool_interface(
    step: ToolStepDefinition, read: DefinitionReader, catalogue: StepCatalogue
) -> ToolInterface | None:
    """The interface of a tool step's tool: a built-in from the catalogue, an item tool
    from its pinned version; `None` if it does not resolve."""
    reference = step.tool_reference
    if isinstance(reference, BuiltinToolRef):
        return catalogue.builtin_tool(reference)
    content = read(reference)
    return content.interface() if isinstance(content, ToolContent) else None


def _invalid(
    message: str, site: BindingSite | None = None, *, setting: str | None = None
) -> DmwError:
    details: dict[str, JsonValue] = {"problems": [{"path": "workflow", "message": message}]}
    if site is not None:
        details["site"] = {"within": site.within, "path": site.path}
    if setting is not None:
        details["setting"] = setting
    return DmwError(ErrorCode.DEFINITION_INVALID, message, details=details)
