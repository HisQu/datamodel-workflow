"""Queue and human review of one server-prepared extraction draft."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor

from .queue import QueueSchedule

from .repository import AuditItem

from datamodel_workflow.core.errors import InvalidRequest

from typing import TYPE_CHECKING, Literal
from dataclasses import dataclass
from uuid import uuid4

from ..extraction.prepared import PreparedExtractionRun
from ..extraction.output import ExtractionOutput
from ..extraction.engine import check_extraction_proposal, extraction_validation_input
from ..extraction.models import ExtractionResult
from ..validation.review import ReviewedCQ, reviewed_answers
from ..validation.identity import report_identity
from datamodel_workflow.core.errors import IntegrityViolation, stored_data_errors
from .prepared import CheckFrozenSources, prepared_evidence_documents
from .records import DraftItem, ExtractionReviewItem
from .repository import ThreadRepository
from datamodel_workflow.core.scopes import ThreadScope
from .prepared import make_attempt
from .records import ThreadRecord, may_reselect_after_connection_failure
from .repository import ThreadRevisionConflict
from .repository import ThreadConflict

if TYPE_CHECKING:
    from .service import ThreadService


async def extraction_intent(
    service: ThreadService,
    thread_id: str,
    scope: ThreadScope,
    *,
    expected_revision: int,
    document_id: str,
    intent_item_id: str,
) -> tuple[ThreadRecord, str]:
    """Select a saved message and one linked source for a first draft pilot."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    if thread.revision != expected_revision:
        raise ThreadRevisionConflict("stale thread revision", thread)
    if thread.task != "extraction" or thread.status != "needs_input":
        raise ThreadConflict("this thread cannot start a new extraction pilot", thread)
    if document_id not in {doc.document_id for doc in thread.documents}:
        raise InvalidRequest(
            "select a document linked to this thread",
            code="thread.extraction.document_not_linked",
        )
    message = await repository.item_for(thread, intent_item_id)
    if message is None or message.type != "user_message":
        raise InvalidRequest(
            "select a saved message from this thread",
            code="thread.intent.message_invalid",
        )
    if thread.work:
        current = thread.current_draft
        if current is None:
            if not may_reselect_after_connection_failure(thread):
                raise ThreadConflict(
                    "retry the frozen attempt before starting a correction", thread
                )
            return thread, str(message.body.text)
        review = await repository.extraction_review_item(thread, current.item_id)
        if (
            review is None
            or review.type != "extraction_review"
            or review.body.draft_revision != current.revision
            or review.body.decision != "changes_requested"
        ):
            raise ThreadConflict(
                "request changes to the current draft before a new pilot", thread
            )
        if message.sequence <= review.sequence:
            raise InvalidRequest(
                "save a new instruction after requesting changes",
                code="thread.extraction.new_instruction_required",
            )
    return thread, str(message.body.text)


async def enqueue_extraction(
    service: ThreadService,
    thread_id: str,
    scope: ThreadScope,
    *,
    prepared: PreparedExtractionRun,
    expected_revision: int,
    intent_item_id: str,
) -> ThreadRecord:
    """Persist exact candidate, source and provider choice in the existing queue."""
    thread = await service.repository.get(thread_id, scope)
    if prepared.source.document not in thread.documents:
        raise ThreadConflict("source changed since the thread linked it", thread)
    await service.queue.enqueue(
        thread_id,
        scope,
        make_attempt(prepared, (intent_item_id,)),
        prepared,
        expected_revision,
        schedule=QueueSchedule(policy=service.policy),
    )
    return await service.repository.get(thread_id, scope)


async def review_extraction(
    service: ThreadService,
    thread_id: str,
    scope: ThreadScope,
    *,
    expected_revision: int,
    draft_item_id: str,
    draft_revision: int,
    decision: Literal["reviewed", "changes_requested"],
    current_sample_cqs: list[ReviewedCQ] | None = None,
) -> ThreadRecord:
    """Record an owner interpretation of a draft; never grant release authority."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    current = {"item_id": draft_item_id, "revision": draft_revision}
    if (
        thread.task != "extraction"
        or not thread.is_current_draft(draft_item_id, draft_revision)
        or thread.status not in {"needs_input", "needs_review"}
    ):
        raise ThreadConflict("review must select the current extraction draft", thread)
    item = await repository.item_for(thread, draft_item_id)
    if item is None or item.type != "draft":
        raise ThreadConflict("draft audit is incomplete", thread)
    if await repository.extraction_review_item(thread, draft_item_id) is not None:
        raise ThreadConflict("this draft already has a review decision", thread)
    content = item.body.content
    prepared = await repository.prepared_for(thread)
    if (
        not isinstance(prepared, PreparedExtractionRun)
        or not isinstance(content, ExtractionOutput)
        or item.body.attempt_id != thread.current_attempt_id
        or content.candidate_sha256 != prepared.candidate.candidate_sha256
        or content.run_input_sha256 != prepared.input_sha256
    ):
        raise ThreadConflict(
            "draft identities differ from the current prepared run", thread
        )
    if decision == "reviewed" and content.report.valid is not True:
        raise ThreadConflict(
            "resolve the technical validation failures before review", thread
        )
    assessment = None
    if current_sample_cqs is not None:
        if decision != "reviewed":
            raise InvalidRequest(
                "CQ outcomes belong to an explicit reviewed decision",
                code="thread.extraction.cq_decision_required",
            )
        output = content
        if output.proposal is None:
            raise InvalidRequest(
                "CQ review requires the exact instance-data proposal",
                code="thread.extraction.cq_proposal_missing",
            )
        assessment = await check_extraction_proposal(
            prepared,
            output.proposal,
            current_sample_expectations=reviewed_answers(current_sample_cqs),
            bounded_executor=service.acceptance.bounded_executor,
        )
        if (
            not assessment.report.valid
            or assessment.unassessed_cqs
            or assessment.checker_report is None
        ):
            raise InvalidRequest(
                "Reviewed CQ outcomes do not pass the exact source proposal",
                code="thread.extraction.cq_checks_failed",
            )
    await repository.record_item(
        thread_id,
        scope,
        item=AuditItem(
            item_id=uuid4().hex,
            kind="extraction_review",
            body={
                "draft_item_id": draft_item_id,
                "draft_revision": draft_revision,
                "decision": decision,
                "candidate_sha256": content.candidate_sha256,
                "run_input_sha256": content.run_input_sha256,
                "reviewer_id": scope.owner_id,
                "authority": "draft",
                "release_authorized": False,
                **(
                    {
                        "current_sample_cqs": [
                            item.model_dump(mode="json") for item in current_sample_cqs
                        ],
                        "assessment_sha256": assessment.checker_report.report_sha256,
                    }
                    if current_sample_cqs is not None
                    and assessment is not None
                    and assessment.checker_report is not None
                    else {}
                ),
            },
        ),
        expected_revision=expected_revision,
        changes={"status": "accepted" if decision == "reviewed" else "needs_input"},
        required={
            "current_draft": current,
            "status": thread.status,
            "task": "extraction",
            "accept_operation_id": None,
        },
    )
    return await repository.get(thread_id, scope)


@dataclass(frozen=True)
class ReviewedExtraction:
    thread: ThreadRecord
    prepared: PreparedExtractionRun
    output: ExtractionOutput
    draft: DraftItem
    review: ExtractionReviewItem
    assessment: ExtractionResult


async def load_reviewed_extraction(
    repository: ThreadRepository,
    thread_id: str,
    scope: ThreadScope,
    *,
    draft_item_id: str,
    draft_revision: int,
    check_sources: CheckFrozenSources,
    bounded_executor: BoundedExecutor,
) -> ReviewedExtraction:
    """Verify the latest reviewed result and its exact frozen source and checks."""
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    if thread.task != "extraction" or not thread.is_current_draft(
        draft_item_id, draft_revision
    ):
        raise ThreadConflict("Select the latest extraction result for review.", thread)
    draft = await repository.item_for(thread, draft_item_id)
    review = await repository.extraction_review_item(thread, draft_item_id)
    if (
        draft is None
        or draft.type != "draft"
        or draft.body.revision != draft_revision
        or review is None
        or review.type != "extraction_review"
        or review.body.decision != "reviewed"
        or review.body.draft_revision != draft_revision
        or review.body.reviewer_id != scope.owner_id
    ):
        raise ThreadConflict("Extraction needs an exact explicit owner review.", thread)
    attempt = await repository.item_for(thread, draft.body.attempt_id)
    if (
        attempt is None
        or attempt.type != "attempt"
        or attempt.item_id != thread.current_attempt_id
    ):
        raise ThreadConflict(
            "A newer extraction attempt invalidates this result.", thread
        )
    prepared = await repository.prepared_for(thread, attempt.item_id)
    if not isinstance(prepared, PreparedExtractionRun):
        raise IntegrityViolation(
            "Extraction draft refers to another prepared workflow."
        )
    output = draft.body.content
    if not isinstance(output, ExtractionOutput):
        raise IntegrityViolation("Extraction draft refers to another output kind.")
    if (
        output.candidate_sha256 != prepared.candidate.candidate_sha256
        or output.run_input_sha256 != prepared.input_sha256
        or review.body.candidate_sha256 != output.candidate_sha256
        or review.body.run_input_sha256 != output.run_input_sha256
    ):
        raise IntegrityViolation(
            "Extraction review differs from its frozen run and output."
        )
    await check_sources(repository, scope, prepared_evidence_documents(prepared))
    if output.proposal is None or not output.report.valid:
        raise IntegrityViolation(
            "Reviewed extraction has no valid instance-data proposal."
        )
    if output.checker_report is None:
        raise IntegrityViolation("Extraction has no original checker identity.")
    with stored_data_errors():
        original_identity, original_hashes = report_identity(
            extraction_validation_input(prepared, output.proposal),
            output.checker_report.tool_versions,
        )
    if (
        original_identity != output.checker_report.report_sha256
        or original_hashes != output.checker_report.input_hashes
    ):
        raise IntegrityViolation("Extraction checks are missing or changed.")
    raw_reviews = review.body.current_sample_cqs
    if raw_reviews is None:
        raise InvalidRequest(
            "Review the exact source's CQ outcomes before approval or acceptance.",
            code="extraction.acceptance.cq_review_required",
        )
    with stored_data_errors():
        answers = reviewed_answers(
            [
                ReviewedCQ(
                    question_id=value.question_id,
                    reviewed_revision=value.reviewed_revision,
                    ask=value.ask,
                    rows=list(value.rows) if value.rows is not None else None,
                )
                for value in raw_reviews
            ]
        )
    assessment = await check_extraction_proposal(
        prepared,
        output.proposal,
        current_sample_expectations=answers,
        bounded_executor=bounded_executor,
    )
    if (
        not assessment.report.valid
        or assessment.unassessed_cqs
        or assessment.checker_report is None
        or review.body.assessment_sha256 != assessment.checker_report.report_sha256
    ):
        raise IntegrityViolation("Reviewed CQ outcomes are missing or changed.")
    return ReviewedExtraction(thread, prepared, output, draft, review, assessment)
