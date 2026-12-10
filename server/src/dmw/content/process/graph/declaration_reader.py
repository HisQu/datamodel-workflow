"""The declarations read back from a process graph (V22; built provisionally, awaiting
acceptance). Pure.

The runtime declarations are the one source; the graph is their projection
(`declaration_triples.py`, `item_triples.py`). This reads that projection back: a step's or
Workflow's declared inputs and outputs, a Workflow's placed steps with their start mode
and step role, and a tool's interface, item or built-in. Reading back what was written
gives what was declared, which the round-trip test proves on every seed.

An input or output is one with a `schema:position`; what only names a part or a slot has
none. The item classes a change set may hold come back sorted: a graph has no order for
repeated objects.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.model import (
    InputDeclaration,
    OutputDeclaration,
    WorkflowInputDeclaration,
)
from dmw.content.process.graph.declaration_triples import XSD_DOUBLE
from dmw.content.process.graph.item_terms import MODEL_USES, START_MODES, STEP_ROLES
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.tool_parameters import (
    BooleanParameter,
    EnumParameter,
    IntegerParameter,
    NumberParameter,
    StringParameter,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.rdf import Iri, Literal
from dmw.kernel.rdf_vocabularies import (
    P_PLAN,
    RDF,
    SCHEMA,
    SH,
    WFDESC,
    XSD,
    XSD_INTEGER,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from pydantic import JsonValue

    from dmw.content.process.tool_parameters import ToolParameter
    from dmw.content.process.tools import ModelUse
    from dmw.content.process.workflows import StepStart, WorkflowRole
    from dmw.kernel.rdf import Quad, Term

_KEY: Final = DMWP.term("key")
_ACCEPTS: Final = DMWP.term("acceptsDefinition")
_ABSTRACT_STEP: Final = DMWP.term("AbstractStep")
_POSITION: Final = SCHEMA["position"]
_STARTS: Final[Mapping[Iri, StepStart]] = {iri: start for start, iri in START_MODES.items()}
_MODEL_USES: Final[Mapping[Iri, ModelUse]] = {iri: use for use, iri in MODEL_USES.items()}
_ROLES: Final[Mapping[Iri, WorkflowRole]] = {iri: role for role, iri in STEP_ROLES.items()}


@dataclass(frozen=True, slots=True)
class GraphDeclarations:
    """A step's or Workflow's declared inputs and outputs, in order."""

    inputs: tuple[InputDeclaration, ...]
    outputs: tuple[OutputDeclaration, ...]


type Wires = Mapping[str, tuple[str, str]]
"""Input name → (the earlier step's key, its part); a wire from the fork point names no step
of the Workflow, so the graph links it to none and it is not read back."""


@dataclass(frozen=True, slots=True)
class PlacedBinding:
    """What a sub-workflow use fills one abstract step of the nested version with (ADR-0043)."""

    key: str
    """The abstract step's key in the nested version."""
    definition: Iri
    wires: Wires


@dataclass(frozen=True, slots=True)
class PlacedStep:
    """A workflow step: its key, the version it places, its start mode (`None` for a
    sub-workflow), its step role, its wires and, for a sub-workflow, its bindings."""

    key: str
    definition: Iri
    role: WorkflowRole
    start: StepStart | None
    wires: Wires = field(default_factory=dict)
    bindings: tuple[PlacedBinding, ...] = ()
    """By abstract step key."""


@dataclass(frozen=True, slots=True)
class PlacedAbstractStep:
    """An abstract step: what may fill it and its contract, no definition (ADR-0043 D8)."""

    key: str
    accepts: tuple[str, ...]
    """Sorted: a graph has no order for repeated objects."""
    required: bool
    role: WorkflowRole
    start: StepStart
    label: str
    description: str
    wires: Wires


@dataclass(frozen=True, slots=True)
class GraphToolInput:
    accepts: tuple[TypeRef, ...]
    """The types of its stored short names."""
    required: bool
    label: str | None
    description: str | None


@dataclass(frozen=True, slots=True)
class GraphToolOutput:
    produces: TypeRef
    label: str | None
    description: str | None


@dataclass(frozen=True, slots=True)
class GraphTool:
    """A tool's interface, item or built-in."""

    inputs: Mapping[str, GraphToolInput]
    parameters: Mapping[str, ToolParameter]
    outputs: Mapping[str, GraphToolOutput]
    model_use: ModelUse


class DeclarationReader:
    """Reads declarations from the statements of a process graph."""

    __slots__ = ("_objects", "_subjects")

    def __init__(self, quads: Iterable[Quad]) -> None:
        self._objects: dict[tuple[Iri, Iri], set[Term]] = defaultdict(set)
        self._subjects: dict[tuple[Iri, Term], set[Iri]] = defaultdict(set)
        for quad in quads:
            self._objects[quad.subject, quad.predicate].add(quad.object)
            self._subjects[quad.predicate, quad.object].add(quad.subject)

    def declarations(self, version: Iri) -> GraphDeclarations:
        inputs = self._ordered(self._iris(version, WFDESC["hasInput"]))
        outputs = self._ordered(self._iris(version, WFDESC["hasOutput"]))
        return GraphDeclarations(
            inputs=tuple(self._input(node) for node in inputs),
            outputs=tuple(
                OutputDeclaration(name=self._text(node, _KEY), produces=self._types(node))
                for node in outputs
            ),
        )

    def workflow_steps(self, version: Iri) -> tuple[PlacedStep | PlacedAbstractStep, ...]:
        """The Workflow's steps, in order: each follows the one it is preceded by."""
        following: dict[Iri | None, Iri] = {
            self._optional_iri(step, P_PLAN["isPreceededBy"]): step
            for step in self._subjects.get((P_PLAN["isStepOfPlan"], version), ())
        }
        ordered: list[PlacedStep | PlacedAbstractStep] = []
        step = following.get(None)
        while step is not None:
            ordered.append(self._placed(step))
            step = following.get(step)
        return tuple(ordered)

    def _placed(self, step: Iri) -> PlacedStep | PlacedAbstractStep:
        start = self._optional_iri(step, DMWP.term("startMode"))
        role = _ROLES[self._iri(step, DMWP.term("stepRole"))]
        wires = self._wires(self._iris(step, P_PLAN["hasInputVar"]))
        if _ABSTRACT_STEP in self._objects.get((step, RDF["type"]), set()):
            return PlacedAbstractStep(
                key=self._text(step, _KEY),
                accepts=tuple(sorted(accepted.value for accepted in self._iris(step, _ACCEPTS))),
                required=self._boolean(step, SCHEMA["valueRequired"]),
                role=role,
                start=_STARTS[self._iri(step, DMWP.term("startMode"))],
                label=self._text(step, SCHEMA["name"]),
                description=self._optional_text(step, SCHEMA["description"]) or "",
                wires=wires,
            )
        return PlacedStep(
            key=self._text(step, _KEY),
            definition=self._iri(step, DMWP.term("usesDefinition")),
            role=role,
            start=None if start is None else _STARTS[start],
            wires=wires,
            bindings=tuple(
                PlacedBinding(
                    key=self._text(node, _KEY),
                    definition=self._iri(node, DMWP.term("bindsDefinition")),
                    wires=self._wires(self._sinks_below(node)),
                )
                for node in self._iris(step, DMWP.term("hasDefinitionBinding"))
            ),
        )

    def _wires(self, sinks: Iterable[Iri]) -> Wires:
        """Each sink's wire from an earlier step's output, by the sink's key."""
        wires: dict[str, tuple[str, str]] = {}
        for sink in sinks:
            links = self._subjects.get((WFDESC["hasSink"], sink), set())
            if not links:
                continue  # wired to the fork point: no step of the Workflow produces it
            source = self._iri(next(iter(links)), WFDESC["hasSource"])
            producer = self._iri(source, P_PLAN["isOutputVarOf"])
            wires[self._text(sink, _KEY)] = (self._text(producer, _KEY), self._text(source, _KEY))
        return wires

    def _sinks_below(self, node: Iri) -> list[Iri]:
        """A definition binding's wire sinks, `<binding>/inputs/<name>`: a binding is no step,
        so it has no `p-plan:hasInputVar` to list them."""
        below = f"{node.value}/inputs/"
        return sorted(
            sink
            for (subject, predicate), sinks in self._objects.items()
            if predicate == WFDESC["hasSink"]
            for sink in sinks
            if isinstance(sink, Iri) and sink.value.startswith(below)
        )

    def tool(self, tool: Iri) -> GraphTool:
        return GraphTool(
            inputs={
                self._text(node, _KEY): GraphToolInput(
                    accepts=self._types(node),
                    required=self._boolean(node, SCHEMA["valueRequired"]),
                    label=self._optional_text(node, SCHEMA["name"]),
                    description=self._optional_text(node, SCHEMA["description"]),
                )
                for node in self._iris(tool, WFDESC["hasInput"])
            },
            parameters={
                self._text(node, _KEY): self._contract(node)
                for node in self._iris(tool, DMWP.term("toolParameter"))
            },
            outputs={
                self._text(node, _KEY): GraphToolOutput(
                    produces=self._types(node)[0],
                    label=self._optional_text(node, SCHEMA["name"]),
                    description=self._optional_text(node, SCHEMA["description"]),
                )
                for node in self._iris(tool, WFDESC["hasOutput"])
            },
            model_use=_MODEL_USES[self._iri(tool, DMWP.term("hasModelUse"))],
        )

    def _input(self, node: Iri) -> InputDeclaration:
        contract = self._optional_iri(node, DMWP.term("toolParameter"))
        fields = {
            "name": self._text(node, _KEY),
            "accepts": self._types(node),
            "required": self._boolean(node, SCHEMA["valueRequired"]),
            "default": self._json(node),
            "label": self._text(node, SCHEMA["name"]),
            "description": self._optional_text(node, SCHEMA["description"]) or "",
            "parameter": None if contract is None else self._contract(contract),
        }
        destination = self._optional_text(node, DMWP.term("destination"))
        if destination is not None:
            return WorkflowInputDeclaration.model_validate({**fields, "destination": destination})
        return InputDeclaration.model_validate(fields)

    def _types(self, node: Iri) -> tuple[TypeRef, ...]:
        return tuple(
            TypeRef(
                type=self._iri(alternative, DMWP.term("valueType")).value,
                many=self._boolean(alternative, SCHEMA["multipleValues"]),
                segment_type=self._optional_text(alternative, DMWP.term("segmentType")),
                holds=tuple(
                    sorted(iri.value for iri in self._iris(alternative, DMWP.term("holds")))
                ),
            )
            for alternative in self._ordered(self._iris(node, DMWP.term("typeAlternative")))
        )

    def _contract(self, contract: Iri) -> ToolParameter:
        datatype = self._iri(contract, SH["datatype"])
        default = self._json(contract)
        texts = {
            "label": self._optional_text(contract, SCHEMA["name"]),
            "description": self._optional_text(contract, SCHEMA["description"]),
        }
        if self._has(contract, SH["in"]):
            values = tuple(_text(member) for member in self._list(self._iri(contract, SH["in"])))
            return EnumParameter.model_validate(
                {"type": "enum", "values": values, "default": default, **texts}
            )
        if datatype == XSD["string"]:
            pattern = self._optional_text(contract, SCHEMA["valuePattern"])
            return StringParameter.model_validate(
                {
                    "type": "string",
                    "pattern": pattern,
                    "default": default,
                    **texts,
                }
            )
        if datatype == XSD["boolean"]:
            return BooleanParameter.model_validate({"type": "boolean", "default": default, **texts})
        bounds = {
            "minimum": self._optional_number(contract, SCHEMA["minValue"]),
            "maximum": self._optional_number(contract, SCHEMA["maxValue"]),
            "default": default,
            **texts,
        }
        if datatype == XSD_INTEGER:
            return IntegerParameter.model_validate({"type": "integer", **bounds})
        return NumberParameter.model_validate({"type": "number", **bounds})

    def _list(self, cell: Iri) -> list[Term]:
        members: list[Term] = []
        while cell != RDF["nil"]:
            members.append(self._one(cell, RDF["first"]))
            cell = self._iri(cell, RDF["rest"])
        return members

    def _ordered(self, nodes: Iterable[Iri]) -> list[Iri]:
        """The nodes with a position, by it."""
        positioned = [node for node in nodes if self._has(node, _POSITION)]
        return sorted(positioned, key=lambda node: int(_text(self._one(node, _POSITION))))

    def _has(self, subject: Iri, predicate: Iri) -> bool:
        return bool(self._objects.get((subject, predicate)))

    def _one(self, subject: Iri, predicate: Iri) -> Term:
        objects = self._objects.get((subject, predicate), set())
        if len(objects) != 1:
            raise _malformed(subject, predicate)
        return next(iter(objects))

    def _iris(self, subject: Iri, predicate: Iri) -> list[Iri]:
        return sorted(
            object_
            for object_ in self._objects.get((subject, predicate), ())
            if isinstance(object_, Iri)
        )

    def _iri(self, subject: Iri, predicate: Iri) -> Iri:
        object_ = self._one(subject, predicate)
        if not isinstance(object_, Iri):
            raise _malformed(subject, predicate)
        return object_

    def _optional_iri(self, subject: Iri, predicate: Iri) -> Iri | None:
        return self._iri(subject, predicate) if self._has(subject, predicate) else None

    def _text(self, subject: Iri, predicate: Iri) -> str:
        text = self._optional_text(subject, predicate)
        if text is None:
            raise _malformed(subject, predicate)
        return text

    def _optional_text(self, subject: Iri, predicate: Iri) -> str | None:
        """The value of its own, if any; a translation, tagged with its language, is not the
        declaration's (processes.md P-21)."""
        own = [
            object_
            for object_ in self._objects.get((subject, predicate), ())
            if not (isinstance(object_, Literal) and object_.language)
        ]
        if len(own) > 1:
            raise _malformed(subject, predicate)
        return _text(own[0]) if own else None

    def _boolean(self, subject: Iri, predicate: Iri) -> bool:
        return self._text(subject, predicate) == "true"

    def _optional_number(self, subject: Iri, predicate: Iri) -> int | float | None:
        if not self._has(subject, predicate):
            return None
        literal = self._one(subject, predicate)
        if not isinstance(literal, Literal):
            raise _malformed(subject, predicate)
        return float(literal.lexical) if literal.datatype == XSD_DOUBLE else int(literal.lexical)

    def _json(self, subject: Iri) -> JsonValue:
        text = self._optional_text(subject, SCHEMA["defaultValue"])
        value: JsonValue = None if text is None else json.loads(text)
        return value


def _text(term: Term) -> str:
    if not isinstance(term, Literal):
        message = f"Expected a literal, found <{term.value}>."
        raise DmwError(ErrorCode.INTERNAL_ERROR, message)
    return term.lexical


def _malformed(subject: Iri, predicate: Iri) -> DmwError:
    message = f"<{subject.value}> needs exactly one <{predicate.value}>."
    return DmwError(ErrorCode.INTERNAL_ERROR, message)
