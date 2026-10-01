"""Declarative source-field mapping into the existing sourced extraction proposal."""

from __future__ import annotations

import re
from datetime import date
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from rdflib import Graph, Literal as RdfLiteral, URIRef
from rdflib.namespace import RDF, XSD

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import InvalidRequest
from ..extraction.models import ExtractionProposal
from datamodel_workflow.core.models import FrozenModel
from ..generation.applicability import RecipeApplicability, require_applicable_sources
from datamodel_workflow.generation.stages.modelling import AssertionEvidence
from datamodel_workflow.core.source import SourceDocument
from ..rdf import canonical_rdf_input
from datamodel_workflow.core.text_references import SegmentRef, segment_text
from ..validation.models import RdfTerm


def _absolute_iri(value: str) -> str:
    if not urlsplit(value).scheme or any(
        char.isspace() or char in '<>"{}|\\^`' for char in value
    ):
        raise ValueError("mapping terms must be absolute IRIs")
    return value


class MappingField(FrozenModel):
    """One exact source segment, literal conversion and authored semantic decision."""

    segment_id: str = Field(min_length=1, max_length=200)
    predicate_iri: str = Field(min_length=1, max_length=2000)
    datatype: Literal["string", "integer", "decimal", "date", "boolean"] = "string"
    language: str | None = Field(default=None, pattern=r"^[a-zA-Z]+(?:-[a-zA-Z0-9]+)*$")
    transform: Literal["identity", "trim"] = "identity"
    missing: Literal["reject", "omit"] = "reject"
    null_values: tuple[str, ...] = Field(default=("",), max_length=20)
    rationale: str = Field(min_length=1, max_length=2000)

    _predicate = field_validator("predicate_iri")(_absolute_iri)

    @model_validator(mode="after")
    def literal_contract(self) -> Self:
        if self.language is not None and self.datatype != "string":
            raise ValueError("only string mappings can select a language")
        if not self.rationale.strip():
            raise ValueError("mapping requires its authored semantic rationale")
        return self


class MappingRecipe(FrozenModel):
    """Content-addressed recipe; review authority is supplied by its owning release."""

    version: Literal[1] = 1
    recipe_id: str = Field(min_length=1, max_length=200)
    revision: str = Field(min_length=1, max_length=200)
    applicability: RecipeApplicability | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    subject_namespace: str = Field(min_length=1, max_length=2000)
    class_iri: str = Field(min_length=1, max_length=2000)
    class_evidence_segment_id: str = Field(min_length=1, max_length=200)
    class_rationale: str = Field(min_length=1, max_length=2000)
    fields: tuple[MappingField, ...] = Field(min_length=1, max_length=100)

    _terms = field_validator("subject_namespace", "class_iri")(_absolute_iri)

    @model_validator(mode="after")
    def authored_identity(self) -> Self:
        if not self.subject_namespace.endswith(("/", "#")):
            raise ValueError("instance namespace must end in / or #")
        if not self.class_rationale.strip():
            raise ValueError("class mapping requires its authored semantic rationale")
        addresses = [(field.segment_id, field.predicate_iri) for field in self.fields]
        if len(addresses) != len(set(addresses)):
            raise ValueError("mapping repeats one source-field/property rule")
        return self

    @property
    def sha256(self) -> str:
        return json_sha256(self.model_dump(mode="json"))


def _mapping_issue(segment_id: str, kind: str, *, code: str) -> InvalidRequest:
    return InvalidRequest(
        "The source field does not satisfy its mapping rule.",
        code=code,
        issues=({"loc": ["fields", segment_id], "type": kind},),
    )


def _literal(value: str, field: MappingField) -> RdfLiteral:
    valid = True
    if field.datatype == "integer":
        valid = re.fullmatch(r"[+-]?[0-9]+", value) is not None
    elif field.datatype == "decimal":
        valid = (
            re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", value) is not None
        )
    elif field.datatype == "boolean":
        valid = value in {"true", "false", "0", "1"}
    elif field.datatype == "date":
        try:
            valid = re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is not None
            date.fromisoformat(value)
        except ValueError:
            valid = False
    if not valid:
        raise _mapping_issue(
            field.segment_id,
            "mapping_invalid_lexical",
            code="corpus.mapping.literal_lexical",
        )
    if field.language is not None:
        return RdfLiteral(value, lang=field.language, normalize=False)
    return RdfLiteral(value, datatype=URIRef(str(XSD) + field.datatype))


def _evidence(
    source: SourceDocument,
    segment: SegmentRef,
    subject: str,
    predicate: str,
    term: RdfTerm,
    rationale: str,
) -> AssertionEvidence:
    return AssertionEvidence(
        subject_iri=subject,
        predicate_iri=predicate,
        object=term,
        source_id=source.source_id,
        segment_id=segment.segment_id,
        start=segment.start,
        end=segment.end,
        quote=segment_text(segment, source.text),
        basis="interpretation",
        rationale=rationale,
    )


def map_source(recipe: MappingRecipe, source: SourceDocument) -> ExtractionProposal:
    """Map exact source fields without provider calls or review/release authority."""

    require_applicable_sources(recipe.applicability, (source.document,))
    segments = {segment.segment_id: segment for segment in source.segments}
    class_segment = segments.get(recipe.class_evidence_segment_id)
    if class_segment is None:
        raise _mapping_issue(
            recipe.class_evidence_segment_id,
            "mapping_missing_class_evidence",
            code="corpus.mapping.class_evidence_required",
        )
    reference = source.document
    subject = recipe.subject_namespace + json_sha256(
        (reference.project_id, reference.corpus_id, reference.document_id)
    )
    graph = Graph()
    graph.add((URIRef(subject), RDF.type, URIRef(recipe.class_iri)))
    evidence = [
        _evidence(
            source,
            class_segment,
            subject,
            str(RDF.type),
            RdfTerm("uri", recipe.class_iri),
            recipe.class_rationale,
        )
    ]
    for field in recipe.fields:
        segment = segments.get(field.segment_id)
        original = segment_text(segment, source.text) if segment is not None else None
        value = (
            original.strip()
            if original is not None and field.transform == "trim"
            else original
        )
        if value is None or value in field.null_values:
            if field.missing == "omit":
                continue
            raise _mapping_issue(
                field.segment_id,
                "mapping_missing_value",
                code="corpus.mapping.field_required",
            )
        assert segment is not None
        literal = _literal(value, field)
        graph.add((URIRef(subject), URIRef(field.predicate_iri), literal))
        rationale = field.rationale
        if value != original:
            rationale += " Declared trim normalization; the original field remains in the source quote."
        if str(literal) != value:
            rationale += f" Declared {field.datatype} conversion; the original lexical value remains in the source quote."
        evidence.append(
            _evidence(
                source,
                segment,
                subject,
                field.predicate_iri,
                RdfTerm(
                    "literal",
                    str(literal),
                    str(literal.datatype) if literal.datatype else None,
                    literal.language,
                ),
                rationale,
            )
        )
    rdf = canonical_rdf_input("mapped-record.nt", graph, format="nt")
    return ExtractionProposal(
        summary=f"Mapped by {recipe.recipe_id} revision {recipe.revision} ({recipe.sha256}).",
        abox=rdf.content.decode("utf-8"),
        evidence=tuple(evidence),
    )
