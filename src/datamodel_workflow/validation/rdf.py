"""Local RDF loading and schema-reference checks; no import traversal."""

from __future__ import annotations

from collections.abc import Iterable

from rdflib import BNode, Graph, URIRef
from rdflib.namespace import OWL, RDF, RDFS, SH, XSD

from .models import RdfInput, SectionResult, ValidationInput

_SCHEMA_TYPES = {
    OWL.Class,
    RDFS.Class,
    RDF.Property,
    OWL.ObjectProperty,
    OWL.DatatypeProperty,
    OWL.AnnotationProperty,
    RDFS.Datatype,
}
_BUILTIN_PREFIXES = tuple(map(str, (RDF, RDFS, OWL, SH, XSD)))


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


def vocabulary_result(
    tbox: Graph,
    shapes: Graph | None,
    cq_references: Iterable[str],
) -> SectionResult:
    references = set(cq_references)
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
