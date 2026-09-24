"""One-record, read-only extraction preview against a frozen validation contract."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, replace
from multiprocessing.connection import Connection

from gta.completion import CompletionService, Credentials, Message, Usage
from pydantic import Field
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.namespace import RDF

from ..content_hash import json_sha256, utf8_sha256
from ..generation.checks import contract_issues
from ..generation.context import (
    AnnotationIssue, CompletionSelection, FrozenModel, GenerationTurn, ValidationReport,
)
from ..generation.execution import RunBudget, run_stage
from ..generation.pipelines import resolve_installed_pipeline
from ..generation.prompts import render_messages
from ..generation.stages.modelling import (
    AssertionEvidence, AssertionRef, SourceDocument, parse_proposal,
    validate_assertion_evidence,
)
from ..validation.checker import run_check
from ..validation.models import RdfInput, RdfTerm, ValidationReport as ContractReport
from ..validation.bounded import disable_network, run_bounded
from ..validation.rdf import (
    instance_vocabulary, is_schema_axiom_predicate, is_schema_declaration_kind,
    parse_rdf,
)
from .candidate import ExtractionCandidate, verify_candidate


class ExtractionProposal(FrozenModel):
    """Provider output contains instance assertions and proof only."""

    summary: str = Field(min_length=1, max_length=20_000)
    abox: str = Field(max_length=200_000)
    evidence: tuple[AssertionEvidence, ...] = Field(max_length=1_000)


@dataclass(frozen=True)
class ExtractionResult:
    candidate_sha256: str
    run_input_sha256: str
    proposal: ExtractionProposal | None
    report: ValidationReport
    checker_report: ContractReport | None
    unassessed_cqs: tuple[str, ...]
    interpretation_present: bool
    turns: tuple[GenerationTurn, ...]
    transcript: tuple[Message, ...]
    usage_by_call: tuple[Usage, ...]


@dataclass(frozen=True)
class _StageCall:
    selection: CompletionSelection
    messages: tuple[Message, ...]
    feedback_limit: int
    max_output_tokens: int
    request_token_budget: int
    temperature: float | None = None


def _contract_context(candidate: ExtractionCandidate) -> tuple[str, str]:
    contract = candidate.contract
    ontology = "\n\n".join(
        f"Pinned ontology {module.path}:\n{module.content.decode('utf-8')}"
        for module in contract.modules
    )
    shapes = contract.shapes
    assert shapes is not None  # preparation and verification require fixed shapes
    fixed = {
        "shapes": {"path": shapes.path, "content": shapes.content.decode("utf-8")},
        "cqs": [
            {"id": cq.cq_id, "question": cq.question, "query": cq.query,
             "scope": cq.scope, "module_id": cq.module_id}
            for cq in contract.cqs
        ],
        "instruction": "Ontology classes/properties, SHACL shapes and CQ queries are fixed. "
                       "Return only source-supported instance assertions. "
                       "Do not propose or emit schema axioms or new schema terms.",
    }
    return ontology, json.dumps(fixed, ensure_ascii=False, sort_keys=True)


def _instance_assertions(
    abox: Graph, ontology: Graph,
) -> tuple[tuple[AssertionRef, ...], tuple[AnnotationIssue, ...]]:
    classes, properties, schema_terms = instance_vocabulary(ontology)
    assertions: list[AssertionRef] = []
    issues: list[AnnotationIssue] = []
    for subject, predicate, obj in abox:
        location = str(predicate)
        if (
            not isinstance(subject, URIRef) or not isinstance(predicate, URIRef)
            or subject in schema_terms or isinstance(obj, BNode)
        ):
            issues.append(AnnotationIssue(
                code="schema_or_unnamed_assertion", location=location,
                message="extraction requires named instances and cannot modify schema terms",
            ))
            continue
        if predicate == RDF.type:
            if (
                not isinstance(obj, URIRef) or is_schema_declaration_kind(obj)
                or obj not in classes
            ):
                issues.append(AnnotationIssue(
                    code="unknown_class", location=location,
                    message="instance type must be a class in the frozen ontology",
                ))
                continue
        elif is_schema_axiom_predicate(predicate):
            issues.append(AnnotationIssue(
                code="schema_axiom", location=location,
                message="schema predicates are not allowed in extracted instance data",
            ))
            continue
        elif predicate not in properties:
            issues.append(AnnotationIssue(
                code="unknown_property", location=location,
                message="instance predicate must be a property in the frozen ontology",
            ))
            continue
        term = (
            RdfTerm("uri", str(obj)) if isinstance(obj, URIRef)
            else RdfTerm("literal", str(obj), str(obj.datatype) if obj.datatype else None,
                         obj.language)
            if isinstance(obj, Literal) else None
        )
        if term is None:
            issues.append(AnnotationIssue(
                code="unnamed_object", location=location,
                message="blank-node objects cannot carry exact extraction evidence",
            ))
            continue
        assertions.append(AssertionRef(
            subject_iri=str(subject), predicate_iri=str(predicate), object=term,
        ))
    return tuple(assertions), tuple(issues)


def _feedback(issues: tuple[AnnotationIssue, ...]) -> str:
    detail = "\n".join(f"{issue.location}: {issue.code}: {issue.message}" for issue in issues)
    return "Correct the draft extraction JSON without changing the frozen contract.\n" + detail


def _precheck_worker(
    connection: Connection, proposal: ExtractionProposal,
    source: SourceDocument, modules: tuple[RdfInput, ...], max_triples: int,
) -> None:
    """Bound untrusted RDF parsing and exact-source proof in a socket-free child."""
    disable_network()
    try:
        abox = parse_rdf(RdfInput(
            "extracted-record.ttl", proposal.abox.encode("utf-8"), utf8_sha256(proposal.abox),
        ), max_triples)
        ontology = Graph()
        for module in modules:
            ontology += parse_rdf(module, max_triples)
            if len(ontology) > max_triples:
                raise ValueError("combined frozen ontology exceeds triple limit")
        required, data_issues = _instance_assertions(abox, ontology)
        proof = validate_assertion_evidence(
            proposal.abox, proposal.evidence, (source,), required_assertions=required,
        )
        connection.send((*data_issues, *proof.issues))
    except ValueError as error:
        connection.send((AnnotationIssue(
            code="invalid_abox", location="abox", message=str(error),
        ),))
    finally:
        connection.close()


def _bounded_precheck(
    proposal: ExtractionProposal, source: SourceDocument,
    modules: tuple[RdfInput, ...], max_triples: int,
) -> tuple[AnnotationIssue, ...]:
    result = run_bounded(
        _precheck_worker, (proposal, source, modules, max_triples),
        seconds=30.0, label="extraction ABox and source proof",
    )
    if not isinstance(result, tuple) or not all(isinstance(item, AnnotationIssue) for item in result):
        raise ValueError("extraction proof worker returned an invalid result")
    return result


async def run_extraction(
    candidate: ExtractionCandidate, *, source: SourceDocument, intent: str,
    selection: CompletionSelection, service: CompletionService,
    credentials: Credentials | None = None, feedback_limit: int = 0,
    max_output_tokens: int = 4096, request_token_budget: int = 32_000,
    max_total_provider_calls: int = 1,
    max_total_estimated_tokens: int = 32_000,
    deadline_seconds: float = 120.0,
) -> ExtractionResult:
    """Spend one bounded stage on one source; return a draft and offline checks."""
    verify_candidate(candidate)
    if (
        not intent.strip() or len(intent) > 16_000 or len(source.text) > 100_000
        or type(feedback_limit) is not int or not 0 <= feedback_limit <= 3
        or type(max_output_tokens) is not int or not 1 <= max_output_tokens <= 16_384
        or type(request_token_budget) is not int
        or not 1 <= request_token_budget <= 200_000
        or type(max_total_provider_calls) is not int
        or not 1 <= max_total_provider_calls <= 4
        or feedback_limit + 1 > max_total_provider_calls
        or type(max_total_estimated_tokens) is not int
        or not 1 <= max_total_estimated_tokens <= 400_000
    ):
        raise ValueError("extraction run inputs exceed bounded one-record limits")
    stage = resolve_installed_pipeline(candidate.prompt_set, "extraction")[0]
    ontology_context, frozen_constraints = _contract_context(candidate)
    values = {
        "intent": intent,
        "sources": json.dumps(source.model_dump(mode="json"), ensure_ascii=False),
        "datamodel.relevant": ontology_context,
        "frozen_constraints": frozen_constraints,
        "proposal_schema": json.dumps(ExtractionProposal.model_json_schema(), ensure_ascii=False),
    }
    rendered = render_messages(candidate.prompt_set, stage.id, values)
    call = _StageCall(
        selection, tuple(Message(role=role, content=content) for role, content in rendered),
        feedback_limit, max_output_tokens, request_token_budget,
    )
    run_budget = RunBudget(
        max_total_provider_calls, max_total_estimated_tokens, deadline_seconds,
    )
    run_input_sha256 = json_sha256({
        "candidate_sha256": candidate.candidate_sha256,
        "source": source.model_dump(mode="json"),
        "intent": intent,
        "selection": selection.model_dump(mode="json"),
        "feedback_limit": feedback_limit,
        "max_output_tokens": max_output_tokens,
        "request_token_budget": request_token_budget,
        "max_total_provider_calls": max_total_provider_calls,
        "max_total_estimated_tokens": max_total_estimated_tokens,
        "deadline_seconds": deadline_seconds,
    })
    checker_report: ContractReport | None = None

    async def evaluate(raw: str) -> tuple[ExtractionProposal | None, ValidationReport]:
        nonlocal checker_report
        checker_report = None
        proposal, issues = parse_proposal(raw, "extract", ExtractionProposal)
        if proposal is None:
            return None, ValidationReport(valid=False, issues=issues)
        abox_input = RdfInput(
            "extracted-record.ttl", proposal.abox.encode("utf-8"), utf8_sha256(proposal.abox),
        )
        try:
            precheck_issues = await asyncio.to_thread(
                _bounded_precheck, proposal, source, candidate.contract.modules,
                candidate.contract.policy.max_triples,
            )
        except (ValueError, TimeoutError) as error:
            return proposal, ValidationReport(valid=False, issues=(AnnotationIssue(
                code="extraction_precheck_failed", location="abox", message=str(error),
            ),))
        if precheck_issues:
            return proposal, ValidationReport(valid=False, issues=precheck_issues)
        checker_report = await asyncio.to_thread(
            run_check, replace(candidate.contract, abox=abox_input),
        )
        issues = contract_issues(checker_report)
        return proposal, ValidationReport(valid=not issues, issues=issues)

    execution = await run_stage(
        call, evaluate=evaluate, feedback=_feedback, service=service,
        credentials=credentials, run_budget=run_budget,
    )
    verify_candidate(candidate)
    return ExtractionResult(
        candidate.candidate_sha256, run_input_sha256, execution.output,
        execution.report, checker_report,
        tuple(cq.cq_id for cq in checker_report.cqs if cq.comparison.status == "skipped")
        if checker_report else (),
        bool(execution.output and any(
            claim.basis == "interpretation" for claim in execution.output.evidence
        )),
        execution.turns,
        execution.transcript, execution.usage_by_call,
    )
