"""Checker-specific RDF loading and validation results."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor

from collections.abc import Iterable

from rdflib import Graph
from rdflib.compare import isomorphic


from datamodel_workflow.rdf.graphs import (
    RdfInput,
    RdfParseError,
    declared_terms,
    external_references,
    parse_rdf,
    schema_references,
    shape_references,
)
from datamodel_workflow.datamodel.validation.models import (
    SectionResult,
    ValidationInput,
)


def load_graphs(value: ValidationInput) -> tuple[Graph, Graph, Graph | None]:
    tbox = Graph()
    for module in value.modules:
        tbox += parse_rdf(module, value.policy.max_triples)
        if len(tbox) > value.policy.max_triples:
            raise RdfParseError("combined ontology exceeds triple limit")
    abox = parse_rdf(value.abox, value.policy.max_triples)
    shapes = parse_rdf(value.shapes, value.policy.max_triples) if value.shapes else None
    return tbox, abox, shapes


def _shape_union_matches(
    modules: tuple[RdfInput, ...],
    shapes: RdfInput,
    max_triples: int,
) -> bool:
    """Parse candidate shape sources in isolation before ordinary graph loading."""
    combined = Graph()
    for source in modules:
        combined += parse_rdf(source, max_triples)
        if len(combined) > max_triples:
            raise RdfParseError("combined SHACL source modules exceed triple limit")
    return isomorphic(combined, parse_rdf(shapes, max_triples))


def check_shape_union(
    value: ValidationInput,
    *,
    bounded_executor: BoundedExecutor,
) -> SectionResult | None:
    """Prove candidate shapes in an isolated process within the configured limit."""
    if not value.candidate_shape_modules:
        return None
    if value.shapes is None:
        return SectionResult("failed", "combined SHACL is absent")
    try:
        proof = bounded_executor(
            _shape_union_matches,
            (value.candidate_shape_modules, value.shapes, value.policy.max_triples),
            seconds=value.policy.max_seconds,
            label="candidate SHACL source union",
        )
    except (TimeoutError, RdfParseError) as error:
        return SectionResult("failed", str(error))
    if proof:
        return SectionResult(
            "passed", "combined SHACL matches candidate source modules"
        )
    return SectionResult(
        "failed", "combined SHACL differs from pinned shape source modules"
    )


def vocabulary_result(
    tbox: Graph,
    abox: Graph,
    shapes: Graph | None,
    cq_references: Iterable[str],
    *,
    reference_tbox: Graph | None = None,
) -> SectionResult:
    references = set(cq_references) | schema_references(
        tbox if reference_tbox is None else reference_tbox,
        abox,
    )
    notes: tuple[str, ...] = ()
    if shapes is not None:
        shape_refs, notes = shape_references(shapes)
        references.update(shape_refs)
    missing = external_references(references, declared_terms(tbox))
    if missing:
        return SectionResult(
            "failed", "schema references absent from candidate closure", missing + notes
        )
    return SectionResult(
        "passed", "schema references resolve in candidate closure", notes
    )


def coverage_result(
    value: ValidationInput,
    tbox: Graph,
    shapes: Graph | None,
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
        "failed" if issues else "passed", "owned-term coverage checked", issues
    )
