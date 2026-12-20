"""Which shapes rudof runs and which stay with pySHACL: a pure function of the shapes graph.

rudof (0.3.29) departs from pySHACL in ways that would change findings (checks.md, SHACL
engines): it reads no named graphs, fails on SHACL-SPARQL with a blank focus node, writes
its own default messages, ignores a node shape's message on logical constraints, and in
its native mode does not follow `rdfs:subClassOf` for class targets, and it reports `sh:class`
results without the shape's message. So it gets only the
shapes the differential test holds identical: node shapes with class, subjects-of or
objects-of targets whose property shapes each carry exactly one `sh:message` and use only
the constraints listed below. Every other shape stays with pySHACL, with the reason, and
the check's summary says so: nothing is skipped silently.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from rdflib import OWL, RDF, RDFS, SH, BNode, Graph, Literal, URIRef

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from rdflib.term import IdentifiedNode, Node

_TARGETS: Final = frozenset({SH.targetClass, SH.targetSubjectsOf, SH.targetObjectsOf})
_ALL_TARGETS: Final = _TARGETS | {SH.targetNode}
_ANNOTATIONS: Final = frozenset({RDF.type, RDFS.comment, RDFS.label, SH.name, SH.description})
_NODE_SHAPE_PREDICATES: Final = _ANNOTATIONS | _TARGETS | {SH.property, SH.message, SH.severity}
_PROPERTY_CONSTRAINTS: Final = frozenset(
    {SH.minCount, SH.maxCount, SH.datatype, SH["in"], SH.hasValue}
)
"""rudof 0.3.29 drops the shape's message on `sh:class` results, so `sh:class` stays out."""
_PROPERTY_SHAPE_PREDICATES: Final = (
    _ANNOTATIONS | _PROPERTY_CONSTRAINTS | {SH.path, SH.message, SH.severity}
)
_SEVERITIES: Final = frozenset({SH.Violation, SH.Warning, SH.Info})
_CLASS_TYPES: Final = frozenset({RDFS.Class, OWL.Class})


@dataclass(frozen=True, slots=True)
class PyshaclShape:
    shape: IdentifiedNode
    reason: str


@dataclass(frozen=True, slots=True)
class ShapeRouting:
    rudof: tuple[IdentifiedNode, ...]
    pyshacl: tuple[PyshaclShape, ...]

    def reasons(self) -> list[str]:
        """Each distinct reason once, in a stable order."""
        return sorted({routed.reason for routed in self.pyshacl})


def route_shapes(shapes: Graph) -> ShapeRouting:
    """Every shape with a target, sent to rudof or kept with pySHACL with the reason."""
    rudof: list[IdentifiedNode] = []
    pyshacl: list[PyshaclShape] = []
    for shape in _targeted_shapes(shapes):
        reason = _pyshacl_reason(shapes, shape)
        if reason is None:
            rudof.append(shape)
        else:
            pyshacl.append(PyshaclShape(shape, reason))
    return ShapeRouting(tuple(rudof), tuple(pyshacl))


def shapes_subgraph(shapes: Graph, roots: Iterable[IdentifiedNode]) -> Graph:
    """The roots with their blank-node descriptions and property shapes."""
    subgraph = Graph(bind_namespaces="none")
    for triple in _described(shapes, roots, follow_property_iris=True):
        subgraph.add(triple)
    return subgraph


def without_shapes(shapes: Graph, roots: Iterable[IdentifiedNode]) -> Graph:
    """The shapes graph less the roots and their blank-node descriptions. A property shape
    with an IRI stays: another shape may use it."""
    removed = set(_described(shapes, roots, follow_property_iris=False))
    rest = Graph(bind_namespaces="none")
    for triple in shapes:
        if triple not in removed:
            rest.add(triple)
    return rest


def _targeted_shapes(shapes: Graph) -> list[IdentifiedNode]:
    targeted = {
        subject
        for predicate in _ALL_TARGETS
        for subject in shapes.subjects(predicate, None)
        if isinstance(subject, URIRef | BNode)
    }
    for node_shape in shapes.subjects(RDF.type, SH.NodeShape):
        if isinstance(node_shape, URIRef | BNode) and _types(shapes, node_shape) & _CLASS_TYPES:
            targeted.add(node_shape)
    return sorted(targeted, key=str)


def _pyshacl_reason(shapes: Graph, shape: IdentifiedNode) -> str | None:  # noqa: PLR0911 - one reason per rule
    if _types(shapes, shape) & _CLASS_TYPES:
        return "an implicit class target"
    if (None, None, shape) in shapes:
        return "a shape another shape refers to"
    if shapes.value(shape, SH.path) is not None:
        return "a property shape with its own target"
    if (shape, SH.targetNode, None) in shapes:
        return "sh:targetNode"
    unsupported = _unsupported(shapes, shape, _NODE_SHAPE_PREDICATES)
    if unsupported is not None:
        return "SHACL-SPARQL" if unsupported == SH.sparql else _name(unsupported)
    if not _valid_severity(shapes, shape):
        return "a severity other than violation, warning or info"
    for property_shape in shapes.objects(shape, SH.property):
        if not isinstance(property_shape, URIRef | BNode):
            return "a property shape that is not a node"
        reason = _property_shape_reason(shapes, property_shape)
        if reason is not None:
            return reason
    return None


def _property_shape_reason(shapes: Graph, property_shape: IdentifiedNode) -> str | None:
    if any(True for predicate in _ALL_TARGETS if (property_shape, predicate, None) in shapes):
        return "a property shape with its own target"
    unsupported = _unsupported(shapes, property_shape, _PROPERTY_SHAPE_PREDICATES)
    if unsupported is not None:
        return f"{_name(unsupported)} in a property shape"
    if not isinstance(shapes.value(property_shape, SH.path), URIRef):
        return "a property path other than one IRI"
    messages = list(shapes.objects(property_shape, SH.message))
    if len(messages) != 1 or not isinstance(messages[0], Literal):
        return "a property shape without exactly one sh:message"
    if not _valid_severity(shapes, property_shape):
        return "a severity other than violation, warning or info"
    return None


def _unsupported(shapes: Graph, node: IdentifiedNode, allowed: frozenset[Node]) -> Node | None:
    return min(
        (predicate for predicate in shapes.predicates(node, None) if predicate not in allowed),
        key=str,
        default=None,
    )


def _valid_severity(shapes: Graph, node: IdentifiedNode) -> bool:
    severities = list(shapes.objects(node, SH.severity))
    return len(severities) <= 1 and all(severity in _SEVERITIES for severity in severities)


def _types(shapes: Graph, node: IdentifiedNode) -> set[Node]:
    return set(shapes.objects(node, RDF.type))


def _described(
    shapes: Graph, roots: Iterable[IdentifiedNode], *, follow_property_iris: bool
) -> Iterator[tuple[Node, Node, Node]]:
    pending = list(roots)
    seen: set[Node] = set()
    while pending:
        node = pending.pop()
        if node in seen:
            continue
        seen.add(node)
        for triple in shapes.triples((node, None, None)):
            yield triple
            _, predicate, object_ = triple
            if isinstance(object_, BNode) or (
                follow_property_iris and predicate == SH.property and isinstance(object_, URIRef)
            ):
                pending.append(object_)


def _name(predicate: Node) -> str:
    text = str(predicate)
    if text.startswith(str(SH)):
        return f"sh:{text.removeprefix(str(SH))}"
    return text
