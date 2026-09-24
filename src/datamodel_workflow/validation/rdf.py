"""Local RDF loading and schema-reference checks; no import traversal."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from multiprocessing.connection import Connection
from typing import Literal

from rdflib import BNode, Graph, URIRef
from rdflib.compare import isomorphic, to_canonical_graph
from rdflib.namespace import OWL, RDF, RDFS, SH, XSD

from .bounded import disable_network, run_bounded
from .models import RdfInput, SectionResult, ValidationInput


def canonical_rdf_input(
    path: str, graph: Graph, *, format: Literal["turtle", "nt"] = "turtle"
) -> RdfInput:
    """Stable N-Triples bytes, also valid as Turtle when requested."""
    serialized = to_canonical_graph(graph).serialize(format="nt")
    if not isinstance(serialized, str):
        raise ValueError("RDF serializer did not return text")  # noqa: TRY004
    content = "".join(sorted(serialized.splitlines(keepends=True))).encode("utf-8")
    return RdfInput(path, content, hashlib.sha256(content).hexdigest(), format)


_CLASS_TYPES = {OWL.Class, RDFS.Class}
_PROPERTY_TYPES = {
    RDF.Property, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.AnnotationProperty,
}
_SCHEMA_TYPES = _CLASS_TYPES | _PROPERTY_TYPES | {RDFS.Datatype}
_BUILTIN_PREFIXES = tuple(map(str, (RDF, RDFS, OWL, SH, XSD)))
_SCHEMA_LINKS = (
    RDFS.subClassOf, RDFS.subPropertyOf, RDFS.domain, RDFS.range,
    OWL.equivalentClass, OWL.equivalentProperty, OWL.disjointWith,
    OWL.propertyDisjointWith, OWL.inverseOf, OWL.complementOf,
    OWL.onProperty, OWL.someValuesFrom, OWL.allValuesFrom,
    OWL.onClass, OWL.onDataRange, OWL.onDatatype, OWL.datatypeComplementOf,
)
_SCHEMA_LIST_LINKS = (
    OWL.unionOf, OWL.intersectionOf, OWL.disjointUnionOf,
    OWL.propertyChainAxiom, OWL.hasKey, OWL.onProperties,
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
        predicate in _SCHEMA_LINKS or predicate in _SCHEMA_LIST_LINKS
        or predicate in {RDF.first, RDF.rest, OWL.imports, OWL.versionIRI}
        or str(predicate).startswith(str(SH))
    )


def parse_rdf(value: RdfInput, max_triples: int) -> Graph:
    if len(value.content) > 20_000_000:
        raise ValueError(f"{value.path} exceeds the 20 MB input limit")
    graph = Graph()
    try:
        graph.parse(data=value.content, format=value.format)
    except Exception as exc:
        raise ValueError(f"invalid RDF in {value.path}: {exc}") from exc
    if len(graph) > max_triples:
        raise ValueError(f"{value.path} exceeds {max_triples} triples")
    return graph


def load_graphs(value: ValidationInput) -> tuple[Graph, Graph, Graph | None]:
    tbox = Graph()
    for module in value.modules:
        tbox += parse_rdf(module, value.policy.max_triples)
        if len(tbox) > value.policy.max_triples:
            raise ValueError("combined ontology exceeds triple limit")
    abox = parse_rdf(value.abox, value.policy.max_triples)
    shapes = parse_rdf(value.shapes, value.policy.max_triples) if value.shapes else None
    return tbox, abox, shapes


def _shape_union_worker(
    connection: Connection,
    modules: tuple[RdfInput, ...],
    shapes: RdfInput,
    max_triples: int,
) -> None:
    """Parse candidate shape sources in isolation before ordinary graph loading."""
    disable_network()
    try:
        combined = Graph()
        for source in modules:
            combined += parse_rdf(source, max_triples)
            if len(combined) > max_triples:
                raise ValueError("combined SHACL source modules exceed triple limit")
        connection.send(isomorphic(combined, parse_rdf(shapes, max_triples)))
    except Exception as error:  # noqa: BLE001 - fail closed across the process boundary
        connection.send(str(error)[:10_000])
    finally:
        connection.close()


def check_shape_union(value: ValidationInput) -> SectionResult | None:
    """Prove candidate shapes in an isolated process within the configured limit."""
    if not value.candidate_shape_modules:
        return None
    if value.shapes is None:
        return SectionResult("failed", "combined SHACL is absent")
    try:
        proof = run_bounded(
            _shape_union_worker,
            (value.candidate_shape_modules, value.shapes, value.policy.max_triples),
            seconds=min(30.0, value.policy.max_seconds),
            label="candidate SHACL source union",
        )
    except (TimeoutError, ValueError) as error:
        return SectionResult("failed", str(error))
    if proof is True:
        return SectionResult("passed", "combined SHACL matches candidate source modules")
    if proof is False:
        return SectionResult("failed", "combined SHACL differs from pinned shape source modules")
    return SectionResult("failed", str(proof)[:10_000])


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


def _external_references(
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
    refs = {str(predicate) for predicate in graph.predicates() if isinstance(predicate, URIRef)}
    refs.update(
        str(kind) for kind in graph.objects(None, RDF.type)
        if isinstance(kind, URIRef)
    )
    return refs


def schema_references(
    tbox: Graph, abox: Graph,
) -> set[str]:
    """Collect schema positions, leaving individual and annotation values alone.

    This deliberately covers named OWL/RDFS links and schema RDF lists, not all
    possible OWL constructs (notably oneOf/hasValue individual enumerations).
    """
    refs = {str(predicate) for predicate in tbox.predicates() if isinstance(predicate, URIRef)}
    refs.update(data_schema_references(abox))
    for predicate in _SCHEMA_LINKS:
        refs.update(
            str(obj) for obj in tbox.objects(None, predicate)
            if isinstance(obj, URIRef)
        )
    for predicate in _SCHEMA_LIST_LINKS:
        for head in tbox.objects(None, predicate):
            if isinstance(head, (URIRef, BNode)):
                refs.update(_schema_list_terms(tbox, head))
    return refs


def vocabulary_result(
    tbox: Graph,
    abox: Graph,
    shapes: Graph | None,
    cq_references: Iterable[str],
    *,
    reference_tbox: Graph | None = None,
) -> SectionResult:
    # The full closure supplies definitions, while a selected entrypoint graph
    # determines which schema references this validation claims to assess.
    references = set(cq_references) | schema_references(
        tbox if reference_tbox is None else reference_tbox, abox,
    )
    notes: tuple[str, ...] = ()
    if shapes is not None:
        shape_refs, notes = shape_references(shapes)
        references.update(shape_refs)
    missing = _external_references(references, declared_terms(tbox))
    if missing:
        return SectionResult(
            "failed", "schema references absent from candidate closure", missing + notes
        )
    return SectionResult(
        "passed", "schema references resolve in candidate closure", notes
    )


def coverage_result(
    value: ValidationInput, tbox: Graph, shapes: Graph | None
) -> SectionResult:
    if not value.owned_terms:
        return SectionResult("skipped", "no owned-term inventory supplied")
    declared = declared_terms(tbox)
    unknown = tuple(sorted(set(value.owned_terms) - declared))
    targets: set[str] = set()
    if shapes is not None:
        targets, _ = shape_references(shapes)
    missing = tuple(
        sorted(
            term
            for term in value.owned_terms
            if term not in targets
            and not value.unconstrained_terms.get(term, "").strip()
        )
    )
    issues = tuple(f"owned term undeclared: {term}" for term in unknown) + tuple(
        f"owned term lacks shape or explicit exemption: {term}" for term in missing
    )
    return SectionResult(
        "failed" if issues else "passed",
        "owned-term coverage checked",
        issues,
    )
