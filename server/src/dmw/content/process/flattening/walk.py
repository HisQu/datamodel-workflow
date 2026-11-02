"""The walk that flattens a Workflow version (ADR-0043 D5; built provisionally, awaiting
acceptance). Every wire is resolved in the Workflow whose file holds it and carried down by
its absolute destination; a parent fills only what its parts leave open, every wire it
writes must be taken, and absence propagates as D5 step 6 says. Pure but for the definition
reads it is given."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.declarations.model import DESTINATION_SEPARATOR
from dmw.content.process.flattening.plan import (
    KEY_SEPARATOR,
    Absent,
    AbstractOrigin,
    BindingSite,
    FlatSource,
    FlatStep,
    FlatTree,
    ResolvedOutcome,
)
from dmw.content.process.steps import OutputPartName, StepContent
from dmw.content.process.talk_steps import TalkStepDefinition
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
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.process.flattening.plan import DefinitionReader
    from dmw.content.process.workflows import InputBinding, StepStart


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


def flatten_tree(
    content: WorkflowContent,
    reference: VersionRef | None,
    read: DefinitionReader,
    depth: int,
    *,
    leave_open: bool = False,
) -> FlatTree:
    """The Workflow `content`, the version `reference` (`None` for a draft), as a flat tree."""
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


def read_workflow(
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
        child = read_workflow(reference, self.walk.read, self.site(f"steps.{place.index}.workflow"))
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


def _invalid(
    message: str, site: BindingSite | None = None, *, setting: str | None = None
) -> DmwError:
    details: dict[str, JsonValue] = {"problems": [{"path": "workflow", "message": message}]}
    if site is not None:
        details["site"] = {"within": site.within, "path": site.path}
    if setting is not None:
        details["setting"] = setting
    return DmwError(ErrorCode.DEFINITION_INVALID, message, details=details)
