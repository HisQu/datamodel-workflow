"""Pure parsing and source/schema checks for proposed Mode A artifacts.

The provider returns JSON for each stage. These proposals have no review authority;
the caller assigns CQ origin/revision and runs the shared offline contract checker.
"""

from __future__ import annotations

from datamodel_workflow.core.source import SourceDocument

import json
import math
import re
from collections.abc import Mapping
from typing import Literal, Self

from pydantic import BaseModel, Field, ValidationError, model_validator
from rdflib import Graph, URIRef
from rdflib import Literal as RdfLiteral

from datamodel_workflow.core.content_hash import duplicate_free_json_object, utf8_sha256
from datamodel_workflow.rdf.graphs import RdfParseError, parse_rdf
from datamodel_workflow.core.text_references import validate_text_span
from datamodel_workflow.datamodel.validation.models import (
    RdfInput,
    RdfTerm,
    comparable_rdf_term,
)
from datamodel_workflow.core.reports import Issue
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.datamodel.design.cq_lineage import CQConsolidation

_MAX_JSON_BYTES = 256_000
_MAX_RDF_TRIPLES = 100_000
MAX_PROPOSED_QUESTIONS = 100


class ProposedQuestion(FrozenModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,79}$")
    question: str = Field(min_length=1, max_length=2_000)
    rationale: str = Field(min_length=1, max_length=4_000)
    scope: Literal["document", "segment", "corpus"] = "document"

    @model_validator(mode="after")
    def meaningful_text(self) -> Self:
        if not self.question.strip() or not self.rationale.strip():
            raise ValueError("proposed question and rationale need nonempty text")
        return self


def _validate_questions(
    questions: tuple[ProposedQuestion, ...],
    unresolved: tuple[str, ...],
) -> None:
    ids = [question.id for question in questions]
    if len(ids) != len(set(ids)):
        raise ValueError("plan question IDs must be unique")
    if any(not item.strip() or len(item) > 4_000 for item in unresolved):
        raise ValueError("unresolved items need bounded nonempty text")


class CQProposal(FrozenModel):
    """Independent proposed CQ artifact, with no executable or reviewed authority."""

    questions: tuple[ProposedQuestion, ...] = Field(
        max_length=MAX_PROPOSED_QUESTIONS,
    )
    unresolved: tuple[str, ...] = Field(default=(), max_length=100)
    consolidation: CQConsolidation | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def valid_questions(self) -> Self:
        _validate_questions(self.questions, self.unresolved)
        if not self.questions and (
            self.consolidation is None
            or self.consolidation.action not in {"defer", "retire"}
        ):
            raise ValueError(
                "empty questions require an explicit defer or retire decision"
            )
        if self.consolidation is not None:
            ids = {question.id for question in self.questions}
            links = self.consolidation.links
            if len(set(links)) != len(links) or any(
                link.source_index >= len(self.consolidation.sources)
                or link.result_question_id not in ids
                for link in links
            ):
                raise ValueError(
                    "CQ consolidation lineage must name exact result questions"
                )
            if {link.result_question_id for link in links} != ids:
                raise ValueError("every consolidated question requires source lineage")
        return self


class AnnotationAccounting(FrozenModel):
    annotation_id: str = Field(min_length=1)
    disposition: Literal["used", "omitted"]
    reason: str = Field(min_length=1)


class PlanProposal(FrozenModel):
    """A model's proposed interpretation, before CQ catalogue promotion."""

    summary: str = Field(min_length=1, max_length=20_000)
    questions: tuple[ProposedQuestion, ...] = Field(
        min_length=1,
        max_length=MAX_PROPOSED_QUESTIONS,
    )
    unresolved: tuple[str, ...] = Field(default=(), max_length=100)
    annotation_accounting: tuple[AnnotationAccounting, ...] = ()

    @model_validator(mode="after")
    def unique_questions(self) -> Self:
        _validate_questions(self.questions, self.unresolved)
        return self


class ProposedQuery(FrozenModel):
    question_id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,79}$")
    query: str = Field(min_length=1, max_length=50_000)


def validate_unique_queries(queries: tuple[ProposedQuery, ...]) -> None:
    ids = [query.question_id for query in queries]
    if len(ids) != len(set(ids)):
        raise ValueError("model query IDs must be unique")


class AssertionRef(FrozenModel):
    subject_iri: str = Field(min_length=1)
    predicate_iri: str = Field(min_length=1)
    object: RdfTerm


class AssertionEvidence(AssertionRef):
    """A claim links one ABox triple to an exact selected source span."""

    source_id: str = Field(pattern=r"^[a-zA-Z0-9_.-]{1,120}$")
    segment_id: str = Field(min_length=1, max_length=200)
    start: int = Field(strict=True, ge=0)
    end: int = Field(strict=True, gt=0)
    quote: str = Field(min_length=1, max_length=20_000)
    basis: Literal["explicit", "interpretation", "unresolved"]
    rationale: str | None = Field(default=None, max_length=4_000)

    @model_validator(mode="after")
    def valid_span(self) -> Self:
        if self.start >= self.end:
            raise ValueError("evidence span requires start < end")
        if self.basis != "explicit" and not (self.rationale or "").strip():
            raise ValueError("interpretation or unresolved evidence needs a rationale")
        return self


class ModelProposal(FrozenModel):
    """The self-contained snippet remains separate from a writable owned patch."""

    summary: str = Field(min_length=1, max_length=20_000)
    tbox: str = Field(min_length=1, max_length=200_000)
    tbox_removals_nt: str = Field(default="", max_length=100_000)
    abox: str = Field(min_length=1, max_length=200_000)
    shapes: str = Field(max_length=200_000)
    shape_removals_nt: str = Field(default="", max_length=100_000)
    queries: tuple[ProposedQuery, ...] = Field(default=(), max_length=100)
    evidence: tuple[AssertionEvidence, ...] = Field(default=(), max_length=1_000)

    @model_validator(mode="after")
    def unique_queries(self) -> Self:
        validate_unique_queries(self.queries)
        return self


def proposal_revision(plan: PlanProposal, model: ModelProposal) -> str:
    """Keep proposed CQ IDs stable across checking, extraction and publication prep."""
    return utf8_sha256(plan.model_dump_json() + model.model_dump_json())


class EvidenceCheck(FrozenModel):
    issues: tuple[Issue, ...]
    coverage_assessed: bool


_JSON_FENCE = re.compile(
    r"\A[ \t\r\n]*```json[ \t]*\r?\n(?P<document>.*?)\r?\n```[ \t\r\n]*\Z",
    re.DOTALL | re.IGNORECASE,
)


def _reject_nonfinite(value: str) -> object:
    raise ValueError(f"non-finite JSON number: {value}")


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("non-finite JSON number")
    return number


def _load(raw: str, stage: str) -> tuple[str | None, tuple[Issue, ...]]:
    try:
        size = len(raw.encode("utf-8"))
    except UnicodeError as error:
        return None, (Issue(code="invalid_json", location=stage, message=str(error)),)
    if size > _MAX_JSON_BYTES:
        return None, (
            Issue(
                code="output_too_large",
                location=stage,
                message=f"stage JSON exceeds {_MAX_JSON_BYTES} bytes",
            ),
        )
    fence = _JSON_FENCE.fullmatch(raw)
    document = fence.group("document") if fence is not None else raw
    try:
        value = json.loads(
            document,
            object_pairs_hook=duplicate_free_json_object,
            parse_constant=_reject_nonfinite,
            parse_float=_finite_float,
        )
    except (ValueError, UnicodeError) as error:
        return None, (Issue(code="invalid_json", location=stage, message=str(error)),)
    if not isinstance(value, dict):
        return None, (
            Issue(
                code="invalid_envelope",
                location=stage,
                message="stage output must be one JSON object",
            ),
        )
    return document, ()


def _parse_error(stage: str, error: ValidationError) -> tuple[Issue, ...]:
    return tuple(
        Issue(
            code="invalid_proposal",
            location=".".join(map(str, item["loc"])) or stage,
            message=item["msg"],
        )
        for item in error.errors(include_url=False)
    )


def parse_proposal[Proposal: BaseModel](
    raw: str,
    stage: str,
    schema: type[Proposal],
) -> tuple[Proposal | None, tuple[Issue, ...]]:
    """Bounded duplicate-free JSON, bare or in one complete JSON code fence."""
    document, issues = _load(raw, stage)
    if issues:
        return None, issues
    assert document is not None
    try:
        return schema.model_validate_json(document), ()
    except ValidationError as error:
        return None, _parse_error(stage, error)


def parse_plan(raw: str) -> tuple[PlanProposal | None, tuple[Issue, ...]]:
    """Parse a strict JSON plan; malformed model output becomes feedback issues."""
    return parse_proposal(raw, "plan", PlanProposal)


def parse_cqs(raw: str) -> tuple[CQProposal | None, tuple[Issue, ...]]:
    """Parse proposed natural-language questions without assigning review authority."""
    value, issues = parse_proposal(raw, "cq", CQProposal)
    if value is not None and (not value.questions or value.consolidation is not None):
        return None, (
            Issue(
                code="cq.proposed_questions",
                location="questions",
                message="AI proposals require questions and cannot assign human decisions",
            ),
        )
    return value, issues


def parse_model(raw: str) -> tuple[ModelProposal | None, tuple[Issue, ...]]:
    """Parse a strict JSON design bundle; it has no approval flags or oracle."""
    return parse_proposal(raw, "model", ModelProposal)


def validate_model_links(plan: PlanProposal, model: ModelProposal) -> tuple[Issue, ...]:
    """A query must refer to a current plan question; gaps stay visible."""
    ids = {question.id for question in plan.questions}
    query_ids = {query.question_id for query in model.queries}
    issues = [
        Issue(
            code="unknown_question",
            location=f"queries.{query_id}",
            message="query does not match a proposed question",
        )
        for query_id in sorted(query_ids - ids)
    ]
    issues.extend(
        Issue(
            code="query_missing",
            location=f"questions.{question_id}",
            message="question has no executable query yet; it remains unassessed",
        )
        for question_id in sorted(ids - query_ids)
    )
    return tuple(issues)


def _matches_object(term: RdfTerm, actual: object) -> bool:
    if term.kind == "uri":
        return isinstance(actual, URIRef) and str(actual) == term.value
    if (
        term.kind != "literal"
        or (term.datatype and term.language)
        or not isinstance(actual, RdfLiteral)
    ):
        return False
    parsed = RdfTerm(
        "literal",
        str(actual),
        str(actual.datatype) if actual.datatype else None,
        actual.language,
    )
    return comparable_rdf_term(term) == comparable_rdf_term(parsed)


def _abox_graph(abox: str, max_triples: int = _MAX_RDF_TRIPLES) -> Graph:
    content = abox.encode("utf-8")
    return parse_rdf(
        RdfInput(path="proposed-abox.ttl", content=content, sha256=utf8_sha256(abox)),
        max_triples,
    )


def validate_evidence(
    model: ModelProposal,
    sources: tuple[SourceDocument, ...],
    *,
    required_assertions: tuple[AssertionRef, ...] | None = None,
) -> EvidenceCheck:
    """Retain the modelling contract while sharing its ABox/source proof checker."""
    return validate_assertion_evidence(
        model.abox,
        model.evidence,
        sources,
        required_assertions=required_assertions,
    )


def _evidence_claim_issue(
    claim: AssertionEvidence,
    sources: Mapping[str, SourceDocument],
    abox: Graph,
    location: str,
) -> Issue | None:
    """Check one exact source citation and its named ABox assertion together."""
    source = sources.get(claim.source_id)
    if source is None:
        return Issue(
            code="unknown_source",
            location=location,
            message="evidence source is not an authorized selected revision",
        )
    segment = next(
        (item for item in source.segments if item.segment_id == claim.segment_id),
        None,
    )
    if segment is None:
        return Issue(
            code="unknown_segment",
            location=location,
            message="evidence segment is not in the selected source",
        )
    try:
        validate_text_span(source.text, claim.start, claim.end)
        if not segment.start <= claim.start < claim.end <= segment.end:
            raise ValueError("evidence span is outside its selected segment")
        if source.text[claim.start : claim.end] != claim.quote:
            raise ValueError("quoted evidence differs from exact source text")
    except ValueError as error:
        return Issue(code="invalid_source_span", location=location, message=str(error))
    if not any(
        _matches_object(claim.object, actual)
        for actual in abox.objects(
            URIRef(claim.subject_iri), URIRef(claim.predicate_iri)
        )
    ):
        return Issue(
            code="unmatched_assertion",
            location=location,
            message="evidence does not identify a supported named ABox triple",
        )
    return None


def validate_assertion_evidence(
    abox_text: str,
    evidence: tuple[AssertionEvidence, ...],
    sources: tuple[SourceDocument, ...],
    *,
    required_assertions: tuple[AssertionRef, ...] | None = None,
    max_triples: int = _MAX_RDF_TRIPLES,
) -> EvidenceCheck:
    """Check citations and optional asserted-relation coverage, not historical truth.

    `None` means coverage was not assessed; an explicit tuple means the caller
    selected the domain assertions requiring source support under its policy.
    """
    issues: list[Issue] = []
    by_id = {source.source_id: source for source in sources}
    if len(by_id) != len(sources):
        issues.append(
            Issue(
                code="duplicate_source",
                location="sources",
                message="source IDs must identify one exact document revision",
            )
        )
    try:
        abox = _abox_graph(abox_text, max_triples)
    except RdfParseError as error:
        return EvidenceCheck(
            issues=(
                *issues,
                Issue(code="invalid_abox", location="abox", message=str(error)),
            ),
            coverage_assessed=required_assertions is not None,
        )
    valid_claims: set[tuple[str, str, RdfTerm]] = set()
    for index, claim in enumerate(evidence):
        location = f"evidence.{index}"
        issue = _evidence_claim_issue(claim, by_id, abox, location)
        if issue is not None:
            issues.append(issue)
            continue
        if claim.basis != "unresolved":
            valid_claims.add(
                (
                    claim.subject_iri,
                    claim.predicate_iri,
                    comparable_rdf_term(claim.object),
                )
            )
    if required_assertions is not None:
        for assertion in required_assertions:
            key = (
                assertion.subject_iri,
                assertion.predicate_iri,
                comparable_rdf_term(assertion.object),
            )
            if key not in valid_claims:
                issues.append(
                    Issue(
                        code="evidence_missing",
                        location=assertion.predicate_iri,
                        message="required domain assertion lacks valid source evidence",
                    )
                )
    return EvidenceCheck(
        issues=tuple(issues), coverage_assessed=required_assertions is not None
    )
