"""Content-addressed RDF inputs, canonical graphs, and schema term scanning."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from rdflib import BNode, Graph, URIRef
from rdflib.compare import to_canonical_graph
from rdflib.exceptions import ParserError
from rdflib.namespace import OWL, RDF, RDFS, SH, XSD

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest


class RdfParseError(ValueError):
    """RDF bytes are malformed or exceed the supplied parsing limits."""


@dataclass(frozen=True)
class RdfInput:
    path: str
    content: bytes
    sha256: str
    format: Literal["turtle", "nt"] = "turtle"


@dataclass(frozen=True)
class ContentInput:
    path: str
    content: bytes
    sha256: str


def verify_file(value: RdfInput | ContentInput) -> None:
    if not value.path or value.path != value.path.strip():
        raise InvalidRequest(
            "RDF input path must be nonempty and trimmed", code="rdf.input.path_invalid"
        )
    if hashlib.sha256(value.content).hexdigest() != value.sha256:
        raise InvalidRequest(
            f"SHA-256 mismatch for {value.path}", code="rdf.input.content_hash_mismatch"
        )
    if isinstance(value, RdfInput) and value.format not in {"turtle", "nt"}:
        raise InvalidRequest(
            f"unsupported offline RDF format for {value.path}",
            code="rdf.input.format_unsupported",
        )


def canonical_rdf_input(
    path: str, graph: Graph, *, format: Literal["turtle", "nt"] = "turtle"
) -> RdfInput:
    """Stable N-Triples bytes, also valid as Turtle when requested."""
    serialized = to_canonical_graph(graph).serialize(format="nt")
    if not isinstance(serialized, str):
        raise IntegrityViolation("RDF serializer did not return text")
    content = "".join(sorted(serialized.splitlines(keepends=True))).encode("utf-8")
    return RdfInput(path, content, hashlib.sha256(content).hexdigest(), format)


_CLASS_TYPES = {OWL.Class, RDFS.Class}
_PROPERTY_TYPES = {
    RDF.Property,
    OWL.ObjectProperty,
    OWL.DatatypeProperty,
    OWL.AnnotationProperty,
}
_SCHEMA_TYPES = _CLASS_TYPES | _PROPERTY_TYPES | {RDFS.Datatype}
_BUILTIN_PREFIXES = tuple(map(str, (RDF, RDFS, OWL, SH, XSD)))
_SCHEMA_LINKS = (
    RDFS.subClassOf,
    RDFS.subPropertyOf,
    RDFS.domain,
    RDFS.range,
    OWL.equivalentClass,
    OWL.equivalentProperty,
    OWL.disjointWith,
    OWL.propertyDisjointWith,
    OWL.inverseOf,
    OWL.complementOf,
    OWL.onProperty,
    OWL.someValuesFrom,
    OWL.allValuesFrom,
    OWL.onClass,
    OWL.onDataRange,
    OWL.onDatatype,
    OWL.datatypeComplementOf,
)
_SCHEMA_LIST_LINKS = (
    OWL.unionOf,
    OWL.intersectionOf,
    OWL.disjointUnionOf,
    OWL.propertyChainAxiom,
    OWL.hasKey,
    OWL.onProperties,
)


def instance_vocabulary(tbox: Graph) -> tuple[set[URIRef], set[URIRef], set[URIRef]]:
    """Classes, usable properties and protected schema subjects in a fixed closure."""
    classes: set[URIRef] = set()
    properties: set[URIRef] = set()
    schema_subjects: set[URIRef] = set()
    for subject, kind in tbox.subject_objects(RDF.type):
        if not isinstance(subject, URIRef):
            continue
        if kind in _SCHEMA_TYPES:
            schema_subjects.add(subject)
        if kind in _CLASS_TYPES:
            classes.add(subject)
        if kind in _PROPERTY_TYPES:
            properties.add(subject)
    return classes, properties, schema_subjects


def is_schema_declaration_kind(term: URIRef) -> bool:
    return term in _SCHEMA_TYPES


def is_schema_axiom_predicate(predicate: URIRef) -> bool:
    """Block ontology/shape edges even when a provider places them in an ABox."""
    return (
        predicate in _SCHEMA_LINKS
        or predicate in _SCHEMA_LIST_LINKS
        or predicate in {RDF.first, RDF.rest, OWL.imports, OWL.versionIRI}
        or str(predicate).startswith(str(SH))
    )


def parse_rdf_syntax(
    content: bytes | str,
    format: Literal["turtle", "nt"],
    *,
    public_id: str | None = None,
) -> Graph:
    """Normalize only native RDF parser failures, without a resource policy."""
    try:
        return Graph().parse(data=content, format=format, publicID=public_id)
    except (SyntaxError, ParserError, UnicodeError, ValueError, IndexError) as error:
        raise RdfParseError(str(error)) from error


def parse_rdf(
    value: RdfInput,
    max_triples: int,
    *,
    max_bytes: int = 20_000_000,
    public_id: str | None = None,
) -> Graph:
    if max_bytes <= 0:
        raise InvalidRequest(
            "RDF input byte limit must be positive", code="rdf.limit.bytes_not_positive"
        )
    if max_triples <= 0:
        raise InvalidRequest(
            "RDF input triple limit must be positive",
            code="rdf.limit.triples_not_positive",
        )
    if len(value.content) > max_bytes:
        raise RdfParseError(f"{value.path} exceeds the {max_bytes} byte input limit")
    try:
        graph = parse_rdf_syntax(value.content, value.format, public_id=public_id)
    except RdfParseError as exc:
        raise RdfParseError(f"invalid RDF in {value.path}: {exc}") from exc
    if len(graph) > max_triples:
        raise RdfParseError(f"{value.path} exceeds {max_triples} triples")
    return graph


def combined_rdf_input(
    path: str,
    sources: tuple[RdfInput, ...],
    *,
    max_triples: int,
    format: Literal["turtle", "nt"] = "turtle",
) -> RdfInput:
    """Build exact canonical union bytes from verified, bounded source graphs."""
    if max_triples <= 0:
        raise InvalidRequest(
            "combined RDF triple limit must be positive",
            code="rdf.limit.triples_not_positive",
        )
    combined = Graph()
    for source in sources:
        verify_file(source)
        combined += parse_rdf(source, max_triples)
        if len(combined) > max_triples:
            raise RdfParseError("combined RDF source modules exceed triple limit")
    return canonical_rdf_input(path, combined, format=format)


def declared_terms(tbox: Graph) -> set[str]:
    return {
        str(subject)
        for subject, kind in tbox.subject_objects(RDF.type)
        if isinstance(subject, URIRef) and kind in _SCHEMA_TYPES
    }


def _shape_path_terms(
    shapes: Graph, node: URIRef | BNode, seen: set[BNode]
) -> set[str]:
    if isinstance(node, URIRef):
        return {str(node)}
    if node in seen:
        return set()
    seen.add(node)
    return set().union(
        *(
            _shape_path_terms(shapes, obj, seen)
            for _, _, obj in shapes.triples((node, None, None))
            if isinstance(obj, (URIRef, BNode))
        )
    )


def shape_references(shapes: Graph) -> tuple[set[str], tuple[str, ...]]:
    refs: set[str] = set()
    notes: list[str] = []
    for predicate in (
        SH.targetClass,
        SH.targetSubjectsOf,
        SH.targetObjectsOf,
        SH.path,
        SH["class"],
        SH.datatype,
    ):
        for obj in shapes.objects(None, predicate):
            if isinstance(obj, URIRef):
                refs.add(str(obj))
            elif predicate == SH.path and isinstance(obj, BNode):
                refs.update(_shape_path_terms(shapes, obj, set()))
                notes.append("complex SHACL path references traversed")
    return refs, tuple(sorted(set(notes)))


def external_references(
    references: Iterable[str], declarations: set[str]
) -> tuple[str, ...]:
    return tuple(
        sorted(
            term
            for term in set(references)
            if term not in declarations and not term.startswith(_BUILTIN_PREFIXES)
        )
    )


def _schema_list_terms(graph: Graph, head: URIRef | BNode) -> set[str]:
    """Follow only RDF lists attached to known OWL class/property positions."""
    refs: set[str] = set()
    seen: set[URIRef | BNode] = set()
    node: URIRef | BNode = head
    while node != RDF.nil and node not in seen:
        seen.add(node)
        for member in graph.objects(node, RDF.first):
            if isinstance(member, URIRef):
                refs.add(str(member))
        tails = tuple(graph.objects(node, RDF.rest))
        if len(tails) != 1 or not isinstance(tails[0], (URIRef, BNode)):
            break
        node = tails[0]
    return refs


def data_schema_references(graph: Graph) -> set[str]:
    refs = {
        str(predicate)
        for predicate in graph.predicates()
        if isinstance(predicate, URIRef)
    }
    refs.update(
        str(kind) for kind in graph.objects(None, RDF.type) if isinstance(kind, URIRef)
    )
    return refs


def schema_references(
    tbox: Graph,
    abox: Graph,
) -> set[str]:
    """Collect schema positions, leaving individual and annotation values alone.

    This deliberately covers named OWL/RDFS links and schema RDF lists, not all
    possible OWL constructs (notably oneOf/hasValue individual enumerations).
    """
    refs = {
        str(predicate)
        for predicate in tbox.predicates()
        if isinstance(predicate, URIRef)
    }
    refs.update(data_schema_references(abox))
    for predicate in _SCHEMA_LINKS:
        refs.update(
            str(obj) for obj in tbox.objects(None, predicate) if isinstance(obj, URIRef)
        )
    for predicate in _SCHEMA_LIST_LINKS:
        for head in tbox.objects(None, predicate):
            if isinstance(head, (URIRef, BNode)):
                refs.update(_schema_list_terms(tbox, head))
    return refs
