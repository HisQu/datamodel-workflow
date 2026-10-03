"""Offline extraction assertion and source-evidence precheck."""

from __future__ import annotations
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.namespace import RDF
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.reports import Issue
from datamodel_workflow.datamodel.design.proposals import (
    AssertionRef,
    validate_assertion_evidence,
)
from datamodel_workflow.core.source import SourceDocument
from ..rdf.graphs import (
    instance_vocabulary,
    is_schema_axiom_predicate,
    is_schema_declaration_kind,
    parse_rdf,
)
from datamodel_workflow.datamodel.validation.models import RdfInput, RdfTerm
from .models import ExtractionProposal


def instance_assertions(
    abox: Graph,
    ontology: Graph,
) -> tuple[tuple[AssertionRef, ...], tuple[Issue, ...]]:
    classes, properties, schema_terms = instance_vocabulary(ontology)
    assertions: list[AssertionRef] = []
    issues: list[Issue] = []
    for subject, predicate, obj in abox:
        location = str(predicate)
        if (
            not isinstance(subject, URIRef)
            or not isinstance(predicate, URIRef)
            or subject in schema_terms
            or isinstance(obj, BNode)
        ):
            issues.append(
                Issue(
                    code="schema_or_unnamed_assertion",
                    location=location,
                    message="extraction requires named instances and cannot modify schema terms",
                )
            )
            continue
        if predicate == RDF.type:
            if (
                not isinstance(obj, URIRef)
                or is_schema_declaration_kind(obj)
                or obj not in classes
            ):
                issues.append(
                    Issue(
                        code="unknown_class",
                        location=location,
                        message="instance type must be a class in the frozen ontology",
                    )
                )
                continue
        elif is_schema_axiom_predicate(predicate):
            issues.append(
                Issue(
                    code="schema_axiom",
                    location=location,
                    message="schema predicates are not allowed in extracted instance data",
                )
            )
            continue
        elif predicate not in properties:
            issues.append(
                Issue(
                    code="unknown_property",
                    location=location,
                    message="instance predicate must be a property in the frozen ontology",
                )
            )
            continue
        term = (
            RdfTerm("uri", str(obj))
            if isinstance(obj, URIRef)
            else RdfTerm(
                "literal",
                str(obj),
                str(obj.datatype) if obj.datatype else None,
                obj.language,
            )
            if isinstance(obj, Literal)
            else None
        )
        if term is None:
            issues.append(
                Issue(
                    code="unnamed_object",
                    location=location,
                    message="blank-node objects cannot carry exact extraction evidence",
                )
            )
            continue
        assertions.append(
            AssertionRef(
                subject_iri=str(subject),
                predicate_iri=str(predicate),
                object=term,
            )
        )
    return tuple(assertions), tuple(issues)


def precheck_proposal(
    proposal: ExtractionProposal,
    source: SourceDocument,
    modules: tuple[RdfInput, ...],
    max_triples: int,
    *,
    additional_sources: tuple[SourceDocument, ...] = (),
) -> tuple[Issue, ...]:
    """Bound untrusted RDF parsing and exact-source proof in a socket-free child."""
    try:
        abox = parse_rdf(
            RdfInput(
                "extracted-record.ttl",
                proposal.abox.encode("utf-8"),
                utf8_sha256(proposal.abox),
            ),
            max_triples,
        )
        ontology = Graph()
        for module in modules:
            ontology += parse_rdf(module, max_triples)
            if len(ontology) > max_triples:
                raise ValueError("combined frozen ontology exceeds triple limit")
        required, data_issues = instance_assertions(abox, ontology)
        proof = validate_assertion_evidence(
            proposal.abox,
            proposal.evidence,
            (source, *additional_sources),
            required_assertions=required,
        )
        return (*data_issues, *proof.issues)
    except ValueError as error:
        return (
            Issue(
                code="invalid_abox",
                location="abox",
                message=str(error),
            ),
        )
