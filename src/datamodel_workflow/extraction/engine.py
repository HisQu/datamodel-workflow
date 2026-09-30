"""One-record, read-only extraction preview against a frozen validation contract."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from dataclasses import dataclass, replace

from gta.completion import CompletionService, Credentials, Message
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.namespace import RDF

from ..bounded_execution import run_bounded
from ..content_hash import utf8_sha256
from ..errors import InvalidRequest
from ..generation.checks import contract_issues
from ..generation.context import (
    AnnotationIssue,
    CompletionSelection,
    ValidationReport,
)
from ..generation.execution import RunBudget, run_stage
from ..generation.limits import RunLimits
from ..generation.prompts import (
    expanded_stage_messages, render_messages, render_followup_messages, validate_followup_messages,
)
from ..generation.stages.modelling import (
    AssertionRef,
    SourceDocument,
    parse_proposal,
    validate_assertion_evidence,
)
from ..rdf import (
    instance_vocabulary,
    is_schema_axiom_predicate,
    is_schema_declaration_kind,
    parse_rdf,
)
from ..validation.checker import run_check
from ..validation.models import ExpectedAnswer, RdfInput, RdfTerm, ValidationInput, applicable_cqs
from ..validation.models import ValidationReport as ContractReport
from .candidate import ExtractionCandidate, verify_candidate
from .models import ExtractionProposal, ExtractionResult
from .prepared import PreparedExtractionRun, require_frozen_messages


@dataclass(frozen=True)
class _StageCall:
    selection: CompletionSelection
    messages: tuple[Message, ...]
    run_limits: RunLimits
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
    }
    return ontology, json.dumps(fixed, ensure_ascii=False, sort_keys=True)


def render_extraction_messages(
    candidate: ExtractionCandidate, source: SourceDocument, intent: str,
) -> tuple[Message, ...]:
    """Prepare exact prompt bytes once from authored rules and fixed contract facts."""
    stage = candidate.prompt_set.stages[0]
    ontology_context, frozen_constraints = _contract_context(candidate)
    values = {
        "intent": intent,
        "sources": json.dumps(source.model_dump(mode="json"), ensure_ascii=False),
        "datamodel.relevant": ontology_context,
        "frozen_constraints": frozen_constraints,
        "proposal_schema": json.dumps(ExtractionProposal.model_json_schema(), ensure_ascii=False),
    }
    return tuple(Message(role=role, content=content)
                 for role, content in render_messages(candidate.prompt_set, stage.id, values))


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


def _precheck_proposal(
    proposal: ExtractionProposal,
    source: SourceDocument, modules: tuple[RdfInput, ...], max_triples: int,
) -> tuple[AnnotationIssue, ...]:
    """Bound untrusted RDF parsing and exact-source proof in a socket-free child."""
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
        return (*data_issues, *proof.issues)
    except ValueError as error:
        return (AnnotationIssue(
            code="invalid_abox", location="abox", message=str(error),
        ),)


async def run_extraction(
    prepared: PreparedExtractionRun, *, service: CompletionService,
    credentials: Credentials | None = None,
) -> ExtractionResult:
    """Spend one bounded stage on one source; return a draft and offline checks."""
    candidate = prepared.candidate
    selection = prepared.selection
    if selection is None or not isinstance(candidate, ExtractionCandidate):
        raise InvalidRequest("Provider execution requires a frozen provider selection and prompt candidate.", code="extraction.execution.provider_prompt_required")
    if prepared.messages is None or candidate.resolved_prompt_sha256 is None:
        raise InvalidRequest("This saved extraction attempt has no frozen messages. Prepare a new attempt before running it.", code="extraction.execution.frozen_messages_required")
    require_frozen_messages(prepared)
    validate_followup_messages(candidate.prompt_set, feedback_limit=prepared.feedback_limit)
    verify_candidate(candidate)
    stage = candidate.prompt_set.stages[0]
    limits = prepared.run_limits
    call = _StageCall(
        selection, prepared.messages,
        limits,
    )
    run_budget = RunBudget(limits)
    checker_report: ContractReport | None = None

    async def evaluate(raw: str) -> tuple[ExtractionProposal | None, ValidationReport]:
        nonlocal checker_report
        checker_report = None
        proposal, issues = parse_proposal(raw, "extract", ExtractionProposal)
        if proposal is None:
            return None, ValidationReport(valid=False, issues=issues)
        checked = await check_extraction_proposal(prepared, proposal)
        checker_report = checked.checker_report
        return proposal, checked.report

    execution = await run_stage(
        call, evaluate=evaluate, feedback=lambda issues: tuple(
            Message(role=role, content=content) for role, content in render_followup_messages(
                expanded_stage_messages(candidate.prompt_set, stage.id, kind="feedback"), issues,
            )
        ), finish=tuple(Message(role=role, content=content) for role, content in render_followup_messages(
            expanded_stage_messages(candidate.prompt_set, stage.id, kind="finish"),
        )), service=service,
        credentials=credentials, run_budget=run_budget,
    )
    verify_candidate(candidate)
    return ExtractionResult(
        candidate.candidate_sha256, prepared.input_sha256, execution.output,
        execution.report, checker_report,
        _unassessed_cqs(candidate.contract, checker_report),
        bool(execution.output and any(
            claim.basis == "interpretation" for claim in execution.output.evidence
        )),
        execution.turns,
        execution.transcript, execution.usage_by_call,
    )


def _unassessed_cqs(contract: ValidationInput, report: ContractReport | None) -> tuple[str, ...]:
    if report is None:
        return ()
    applicable = {cq.cq_id for cq in applicable_cqs(contract)}
    return tuple(cq.cq_id for cq in report.cqs
                 if cq.cq_id in applicable and cq.comparison.status == "skipped")


def extraction_validation_input(
    prepared: PreparedExtractionRun, proposal: ExtractionProposal,
    *, current_sample_expectations: Mapping[str, ExpectedAnswer] | None = None,
) -> ValidationInput:
    """Bind exact proposal bytes and current-source assessment to the frozen contract."""
    return replace(prepared.candidate.contract,
        abox=RdfInput("extracted-record.ttl", proposal.abox.encode("utf-8"), utf8_sha256(proposal.abox)),
        current_sample_expectations=dict(current_sample_expectations or {}),
        policy=replace(prepared.candidate.contract.policy, require_reviewed=current_sample_expectations is not None))


async def check_extraction_proposal(
    prepared: PreparedExtractionRun, proposal: ExtractionProposal,
    *, current_sample_expectations: Mapping[str, ExpectedAnswer] | None = None,
) -> ExtractionResult:
    """Check any sourced draft through the same schema, evidence, CQ and SHACL gate."""
    candidate = prepared.candidate
    verify_candidate(candidate)
    checker_report: ContractReport | None = None
    try:
        issues = await asyncio.to_thread(
            run_bounded, _precheck_proposal,
            (proposal, prepared.source, candidate.contract.modules, candidate.contract.policy.max_triples),
            seconds=candidate.contract.policy.max_seconds,
            label="extraction ABox and source proof",
        )
    except (ValueError, TimeoutError) as error:
        issues = (AnnotationIssue(code="extraction_precheck_failed", location="abox", message=str(error)),)
    if not issues:
        contract = extraction_validation_input(prepared, proposal,
                                               current_sample_expectations=current_sample_expectations)
        checker_report = await asyncio.to_thread(run_check, contract)
        issues = contract_issues(checker_report)
    return ExtractionResult(
        candidate.candidate_sha256, prepared.input_sha256, proposal,
        ValidationReport(valid=not issues, issues=issues), checker_report,
        _unassessed_cqs(candidate.contract, checker_report),
        any(claim.basis == "interpretation" for claim in proposal.evidence), (), (), (),
    )
