"""One-record, read-only extraction preview against a frozen validation contract."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor

from datamodel_workflow.generation.execution import ProviderExecution

import asyncio
import json
from collections.abc import Mapping
from dataclasses import dataclass, replace

from gta.completion import CompletionService, Credentials, Message


from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import InvalidRequest
from ..generation.checks import contract_issues
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.generation.context import CompletionSelection
from ..generation.execution import RunBudget, run_stage
from ..generation.limits import RunLimits
from ..generation.prompts import (
    expanded_stage_messages,
    render_messages,
    render_followup_messages,
    validate_followup_messages,
)
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.generation.stages.modelling import parse_proposal
from ..validation.checker import run_check
from ..validation.models import (
    ExpectedAnswer,
    RdfInput,
    ValidationInput,
    applicable_cqs,
)
from datamodel_workflow.validation.models import DatasetCheckReport as ContractReport
from .candidate import ExtractionCandidate, verify_candidate
from .models import ExtractionProposal, ExtractionResult
from .precheck import precheck_proposal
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
            {
                "id": cq.cq_id,
                "question": cq.question,
                "query": cq.query,
                "scope": cq.scope,
                "module_id": cq.module_id,
            }
            for cq in contract.cqs
        ],
    }
    return ontology, json.dumps(fixed, ensure_ascii=False, sort_keys=True)


def render_extraction_messages(
    candidate: ExtractionCandidate,
    source: SourceDocument,
    intent: str,
) -> tuple[Message, ...]:
    """Prepare exact prompt bytes once from authored rules and fixed contract facts."""
    stage = candidate.prompt_set.stages[0]
    ontology_context, frozen_constraints = _contract_context(candidate)
    values = {
        "intent": intent,
        "sources": json.dumps(source.model_dump(mode="json"), ensure_ascii=False),
        "datamodel.relevant": ontology_context,
        "frozen_constraints": frozen_constraints,
        "proposal_schema": json.dumps(
            ExtractionProposal.model_json_schema(), ensure_ascii=False
        ),
    }
    return tuple(
        Message(role=role, content=content)
        for role, content in render_messages(candidate.prompt_set, stage.id, values)
    )


async def run_extraction(
    prepared: PreparedExtractionRun,
    *,
    service: CompletionService,
    credentials: Credentials | None = None,
    bounded_executor: BoundedExecutor,
) -> ExtractionResult:
    """Spend one bounded stage on one source; return a draft and offline checks."""
    candidate = prepared.candidate
    selection = prepared.selection
    if selection is None or not isinstance(candidate, ExtractionCandidate):
        raise InvalidRequest(
            "Provider execution requires a frozen provider selection and prompt candidate.",
            code="extraction.execution.provider_prompt_required",
        )
    if prepared.messages is None:
        raise InvalidRequest(
            "This saved extraction attempt has no frozen messages. Prepare a new attempt before running it.",
            code="extraction.execution.frozen_messages_required",
        )
    require_frozen_messages(prepared)
    validate_followup_messages(
        candidate.prompt_set, feedback_limit=prepared.feedback_limit
    )
    verify_candidate(candidate)
    stage = candidate.prompt_set.stages[0]
    limits = prepared.run_limits
    call = _StageCall(
        selection,
        prepared.messages,
        limits,
    )
    run_budget = RunBudget(limits)
    checker_report: ContractReport | None = None

    async def evaluate(raw: str) -> tuple[ExtractionProposal | None, StageReport]:
        nonlocal checker_report
        checker_report = None
        proposal, issues = parse_proposal(raw, "extract", ExtractionProposal)
        if proposal is None:
            return None, StageReport(valid=False, issues=issues)
        checked = await check_extraction_proposal(
            prepared, proposal, bounded_executor=bounded_executor
        )
        checker_report = checked.checker_report
        return proposal, checked.report

    execution = await run_stage(
        call,
        evaluate=evaluate,
        feedback=lambda issues: tuple(
            Message(role=role, content=content)
            for role, content in render_followup_messages(
                expanded_stage_messages(
                    candidate.prompt_set, stage.id, kind="feedback"
                ),
                issues,
            )
        ),
        finish=tuple(
            Message(role=role, content=content)
            for role, content in render_followup_messages(
                expanded_stage_messages(candidate.prompt_set, stage.id, kind="finish"),
            )
        ),
        execution=ProviderExecution(service, credentials=credentials),
        run_budget=run_budget,
    )
    verify_candidate(candidate)
    return ExtractionResult(
        candidate.candidate_sha256,
        prepared.input_sha256,
        execution.output,
        execution.report,
        checker_report,
        _unassessed_cqs(candidate.contract, checker_report),
        bool(
            execution.output
            and any(
                claim.basis == "interpretation" for claim in execution.output.evidence
            )
        ),
        execution.turns,
        execution.transcript,
        execution.usage_by_call,
    )


def _unassessed_cqs(
    contract: ValidationInput, report: ContractReport | None
) -> tuple[str, ...]:
    if report is None:
        return ()
    applicable = {cq.cq_id for cq in applicable_cqs(contract)}
    return tuple(
        cq.cq_id
        for cq in report.cqs
        if cq.cq_id in applicable and cq.comparison.status == "skipped"
    )


def extraction_validation_input(
    prepared: PreparedExtractionRun,
    proposal: ExtractionProposal,
    *,
    current_sample_expectations: Mapping[str, ExpectedAnswer] | None = None,
) -> ValidationInput:
    """Bind exact proposal bytes and current-source assessment to the frozen contract."""
    return replace(
        prepared.candidate.contract,
        abox=RdfInput(
            "extracted-record.ttl",
            proposal.abox.encode("utf-8"),
            utf8_sha256(proposal.abox),
        ),
        current_sample_expectations=dict(current_sample_expectations or {}),
        policy=replace(
            prepared.candidate.contract.policy,
            require_reviewed=current_sample_expectations is not None,
        ),
    )


async def check_extraction_proposal(
    prepared: PreparedExtractionRun,
    proposal: ExtractionProposal,
    *,
    current_sample_expectations: Mapping[str, ExpectedAnswer] | None = None,
    bounded_executor: BoundedExecutor,
) -> ExtractionResult:
    """Check any sourced draft through the same schema, evidence, CQ and SHACL gate."""
    candidate = prepared.candidate
    verify_candidate(candidate)
    checker_report: ContractReport | None = None
    try:
        issues = await asyncio.to_thread(
            bounded_executor,
            precheck_proposal,
            (
                proposal,
                prepared.source,
                candidate.contract.modules,
                candidate.contract.policy.max_triples,
            ),
            seconds=candidate.contract.policy.max_seconds,
            label="extraction ABox and source proof",
        )
    except (ValueError, TimeoutError) as error:
        issues = (
            Issue(
                code="extraction_precheck_failed", location="abox", message=str(error)
            ),
        )
    if not issues:
        contract = extraction_validation_input(
            prepared, proposal, current_sample_expectations=current_sample_expectations
        )
        checker_report = await asyncio.to_thread(
            run_check, contract, bounded_executor=bounded_executor
        )
        issues = contract_issues(checker_report)
    return ExtractionResult(
        candidate.candidate_sha256,
        prepared.input_sha256,
        proposal,
        StageReport(valid=not issues, issues=issues),
        checker_report,
        _unassessed_cqs(candidate.contract, checker_report),
        any(claim.basis == "interpretation" for claim in proposal.evidence),
        (),
        (),
        (),
    )
