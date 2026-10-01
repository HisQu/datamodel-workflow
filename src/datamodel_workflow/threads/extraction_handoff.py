"""Resolve a saved extraction exception into bounded modelling context."""

from __future__ import annotations

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)

from datetime import UTC, datetime
import json
from collections import Counter

from ..extraction.output import ExtractionOutput
from ..extraction.prepared import PreparedExtractionRun
from ..generation.stages.modelling import AssertionEvidence
from datamodel_workflow.core.text_references import validate_text_span
from .carry_forward import carry_forward
from .context_items import context_audit_item
from .context_models import CarryContext, ExtractionExceptionContext
from datamodel_workflow.threads.models import ThreadCreate
from datamodel_workflow.core.scopes import ThreadScope
from .records import ThreadRecord, stored_thread
from .repository import ThreadConflict, ThreadRepository


def _selected_evidence(
    content: ExtractionOutput,
    prepared: PreparedExtractionRun,
    index: int,
) -> AssertionEvidence:
    evidence = content.proposal.evidence if content.proposal else ()
    if index >= len(evidence):
        raise InvalidRequest(
            "select source evidence from the saved extraction proposal",
            code="thread.extraction.handoff_evidence_invalid",
        )
    selected = evidence[index]
    source = prepared.source
    segment = next(
        (item for item in source.segments if item.segment_id == selected.segment_id),
        None,
    )
    if selected.source_id != source.source_id or segment is None:
        raise IntegrityViolation(
            "selected evidence does not identify the frozen source"
        )
    with stored_data_errors():
        validate_text_span(source.text, selected.start, selected.end)
    if (
        not segment.start <= selected.start < selected.end <= segment.end
        or source.text[selected.start : selected.end] != selected.quote
    ):
        raise IntegrityViolation(
            "selected evidence differs from the frozen source span"
        )
    return selected


def render_exception_diagnostic(exception: ExtractionExceptionContext) -> str:
    """Supply labelled diagnostic data to Mode A without instruction authority."""
    evidence = exception.evidence
    report = exception.observed_report
    data = {
        "source": exception.source.model_dump(mode="json"),
        "selected_evidence": evidence.model_dump(mode="json"),
        "candidate_sha256": exception.candidate_sha256,
        "run_input_sha256": exception.run_input_sha256,
        "validation": report.model_dump(mode="json"),
    }
    diagnostic = json.dumps(
        {"extraction_diagnostic": data}, ensure_ascii=False, sort_keys=True
    )
    if len(diagnostic) > 16_000:
        raise InvalidRequest(
            "extraction diagnostic exceeds the modelling correction limit",
            code="thread.extraction.handoff_diagnostic_limit",
        )
    return diagnostic


async def extraction_exception_context(
    repository: ThreadRepository,
    source: ThreadRecord,
    scope: ThreadScope,
    *,
    new_thread_id: str,
    draft_item_id: str,
    draft_revision: int,
    evidence_index: int,
    reason: str,
) -> tuple[ThreadCreate, CarryContext]:
    """Read exact immutable attempt/draft items; never infer a model defect."""
    if (
        source.task != "extraction"
        or not source.is_current_draft(draft_item_id, draft_revision)
        or source.current_attempt_id is None
    ):
        raise ThreadConflict("select the current saved extraction draft", source)
    draft = await repository.item_for(source, draft_item_id)
    attempt = await repository.item_for(source, source.current_attempt_id)
    if (
        draft is None
        or draft.type != "draft"
        or attempt is None
        or attempt.type != "attempt"
    ):
        raise IntegrityViolation("saved extraction audit is incomplete")
    prepared = await repository.prepared_for(source, attempt.item_id)
    if not isinstance(prepared, PreparedExtractionRun):
        raise IntegrityViolation("selected attempt is not an extraction")
    content = draft.body.content
    if not isinstance(content, ExtractionOutput):
        raise IntegrityViolation("selected draft is not an extraction")
    if (
        draft.body.attempt_id != attempt.item_id
        or draft.body.revision != draft_revision
        or content.candidate_sha256 != prepared.candidate.candidate_sha256
        or content.run_input_sha256 != prepared.input_sha256
        or attempt.body.documents != (prepared.source.document,)
        or prepared.source.document not in source.documents
    ):
        raise IntegrityViolation("saved extraction identities differ")
    selected = _selected_evidence(content, prepared, evidence_index)
    if not reason.strip():
        raise InvalidRequest(
            "explain why the source interpretation needs reconsideration",
            code="thread.extraction.handoff_reason_required",
        )
    request = ThreadCreate(
        **scope.model_dump(),
        thread_id=new_thread_id,
        task="datamodel",
        branch=source.branch,
        documents=(prepared.source.document,),
        initial_message=reason.strip(),
        initial_status="queued",
    )
    checker = content.checker_report
    exception = ExtractionExceptionContext.model_validate_json(
        json.dumps(
            {
                "source_thread_id": source.thread_id,
                "source_revision": source.revision,
                "attempt_id": attempt.item_id,
                "draft_item_id": draft_item_id,
                "draft_revision": draft_revision,
                "evidence_index": evidence_index,
                "reason": reason.strip(),
                "source": prepared.source.document.model_dump(mode="json"),
                "candidate_sha256": prepared.candidate.candidate_sha256,
                "run_input_sha256": prepared.input_sha256,
                "model_draft": (
                    prepared.candidate.model_draft.model_dump(mode="json")
                    if prepared.candidate.model_draft
                    else None
                ),
                "authority": "draft",
                "release_authorized": False,
                "evidence": selected.model_dump(mode="json"),
                "observed_report": {
                    "valid": content.report.valid,
                    "issue_counts": dict(
                        Counter(issue.code for issue in content.report.issues)
                    ),
                    "issue_details": "saved extraction draft item",
                    "checker_report_sha256": checker.report_sha256 if checker else None,
                    "checker": (
                        {
                            "shacl": {
                                "status": checker.shacl.status,
                                "detail": checker.shacl.detail,
                            },
                            "cqs": [
                                {
                                    "cq_id": cq.cq_id,
                                    "execution": {"status": cq.execution.status},
                                    "comparison": {"status": cq.comparison.status},
                                }
                                for cq in checker.cqs
                            ],
                        }
                        if checker
                        else None
                    ),
                    "unassessed_cqs": list(content.unassessed_cqs),
                },
            }
        )
    )
    draft_thread, first = ThreadRepository.initial_documents(request, datetime.now(UTC))
    context = carry_forward(stored_thread(draft_thread), [context_audit_item(first)])
    render_exception_diagnostic(exception)
    context = context.model_copy(update={"extraction_exception": exception})
    return request, context
