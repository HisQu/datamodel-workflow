"""Task-specific accepted records, kept separate from the slot journal."""

from __future__ import annotations

from typing import Any

from ...corpus.models import CorpusReadAccessDenied
from datamodel_workflow.core.errors import IntegrityViolation
from ..modelling_drafts import reviewed_cq_output, reviewed_model_output
from datamodel_workflow.threads.models import AcceptCommand
from datamodel_workflow.core.scopes import AcceptedScope
from ..prepared import CheckFrozenSources
from ..repository import MongoDocument, ThreadConflict, ThreadRepository


async def annotation_record(
    repository: ThreadRepository,
    command: AcceptCommand,
) -> tuple[MongoDocument, MongoDocument]:
    thread = await repository.get(command.thread_id, command)
    if thread.task != "annotation":
        raise ThreadConflict("only annotation drafts can be accepted", thread)
    if thread.status != "needs_review" or not thread.is_current_draft(
        command.draft_item_id, command.draft_revision
    ):
        raise ThreadConflict("draft is stale or thread is not reviewable", thread)
    draft_item = await repository.item_for(thread, command.draft_item_id)
    if (
        draft_item is None
        or draft_item.type != "draft"
        or draft_item.body.revision != command.draft_revision
    ):
        raise IntegrityViolation("current annotation draft audit is missing")
    draft = draft_item.body
    attempt_item = await repository.item_for(thread, draft.attempt_id)
    if attempt_item is None or attempt_item.type != "attempt":
        raise IntegrityViolation("annotation draft frozen attempt audit is missing")
    attempt = attempt_item.body
    if command.document not in attempt.documents:
        raise ThreadConflict("document is not frozen in this attempt")
    accepted_scope = AcceptedScope(
        project_id=command.project_id,
        branch=thread.branch,
        task=thread.task,
        snapshot_sha256=attempt.snapshot.closure_sha256,
        document=command.document,
    ).model_dump(mode="json")
    record = {
        "content": draft.content.model_dump(mode="json", exclude_unset=True),
        "annotation_links": list(draft.annotation_links),
        "ontology_links": list(draft.ontology_links),
        "provenance": {
            "thread_id": command.thread_id,
            "attempt_id": draft.attempt_id,
            "draft_item_id": command.draft_item_id,
            "draft_revision": command.draft_revision,
            "operation_id": command.operation_id,
            "intent_item_ids": list(attempt.intent_item_ids),
            "prompt": attempt.prompt.model_dump(mode="json")
            if attempt.prompt is not None
            else None,
            "cqs": [item.model_dump(mode="json") for item in attempt.cqs],
            "shapes": [item.model_dump(mode="json") for item in attempt.shapes],
            "snapshot": attempt.snapshot.model_dump(mode="json"),
            "context_identity_sha256": attempt.context_identity_sha256,
            "example_documents": [
                item.model_dump(mode="json") for item in attempt.example_documents
            ],
            "example_selection_reason": attempt.example_selection_reason,
        },
    }
    return accepted_scope, record


async def model_record(
    repository: ThreadRepository,
    command: AcceptCommand,
    check_sources: CheckFrozenSources | None,
) -> tuple[MongoDocument, MongoDocument]:
    if check_sources is None:
        raise CorpusReadAccessDenied("current corpus check is unavailable")
    reviewed = await reviewed_model_output(
        repository,
        command.thread_id,
        command,
        draft_item_id=command.draft_item_id,
        draft_revision=command.draft_revision,
        check_frozen_sources=check_sources,
    )
    sources = reviewed.prepared.inputs.evidence.sources
    if len(sources) != 1 or sources[0].document != command.document:
        raise ThreadConflict("model example requires one exact primary source")
    selected = reviewed.selected
    assert selected.plan is not None and selected.model is not None
    accepted_scope = AcceptedScope(
        project_id=command.project_id,
        branch=reviewed.thread.branch,
        task="datamodel",
        snapshot_sha256=reviewed.prepared.inputs.scope.snapshot.closure_sha256,
        document=command.document,
    ).model_dump(mode="json")
    record: dict[str, Any] = {
        "content": {
            "explanation": selected.plan.summary,
            "tbox": selected.model.tbox,
            "abox": selected.model.abox,
        },
        "provenance": {
            "thread_id": command.thread_id,
            "attempt_id": reviewed.draft.body.attempt_id,
            "draft_item_id": command.draft_item_id,
            "draft_revision": command.draft_revision,
            "operation_id": command.operation_id,
            "review_item_id": reviewed.review.item_id,
            "output_sha256": reviewed.output_sha256,
            "snapshot": reviewed.prepared.inputs.scope.snapshot.model_dump(mode="json"),
            "evidence_documents": [
                ref.model_dump(mode="json") for ref in reviewed.evidence_documents
            ],
        },
    }
    return accepted_scope, record


async def cq_record(
    repository: ThreadRepository,
    command: AcceptCommand,
    check_sources: CheckFrozenSources | None,
) -> tuple[MongoDocument, MongoDocument]:
    """Share reviewed proposed questions; executable checks remain separately reviewed."""
    if check_sources is None:
        raise CorpusReadAccessDenied("current corpus check is unavailable")
    reviewed = await reviewed_cq_output(
        repository,
        command.thread_id,
        command,
        draft_item_id=command.draft_item_id,
        draft_revision=command.draft_revision,
        check_frozen_sources=check_sources,
    )
    sources = reviewed.prepared.inputs.evidence.sources
    if len(sources) != 1 or sources[0].document != command.document:
        raise ThreadConflict("CQ example requires one exact primary source")
    proposal = reviewed.proposal
    scope = AcceptedScope(
        project_id=command.project_id,
        branch=reviewed.thread.branch,
        task="cq",
        snapshot_sha256=reviewed.prepared.inputs.scope.snapshot.closure_sha256,
        document=command.document,
    )
    return scope.model_dump(mode="json"), {
        "content": proposal.model_dump(mode="json"),
        "provenance": {
            "thread_id": command.thread_id,
            "attempt_id": reviewed.draft.body.attempt_id,
            "draft_item_id": command.draft_item_id,
            "draft_revision": command.draft_revision,
            "operation_id": command.operation_id,
            "review_item_id": reviewed.review.item_id,
            "output_sha256": reviewed.output_sha256,
            "snapshot": reviewed.prepared.inputs.scope.snapshot.model_dump(mode="json"),
            "evidence_documents": [
                reference.model_dump(mode="json")
                for reference in reviewed.evidence_documents
            ],
        },
    }
