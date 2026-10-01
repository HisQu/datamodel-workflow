"""Owner decisions over a paused stage in the existing modelling attempt."""

from __future__ import annotations

from .repository import AuditItem

from ..generation.modelling_inputs import prepared_prompt_set
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)

from datetime import timedelta
from typing import Any

from pydantic import BaseModel

from datamodel_workflow.core.content_hash import json_sha256
from ..generation.modelling_checkpoint import restore_checkpoint_prefix
from ..generation.modelling_inputs import PreparedModellingRun
from datamodel_workflow.core.result_kinds import PREPARED_CQS
from ..generation.saved_artifacts import bound_artifact_ref, selected_saved_artifact
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.models import transition_status
from .item_bodies import StageReviewRequest
from .queue import now_utc
from .records import ThreadRecord
from .repository import ThreadRevisionConflict
from .repository import MongoDocument, ThreadConflict
from .service import ThreadService


async def stage_review_context(
    service: ThreadService,
    thread_id: str,
    scope: ThreadScope,
) -> tuple[ThreadRecord, dict[str, Any]]:
    """Resolve one exact gate and its frozen checkpoint prefix for display or decision."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    gate = thread.pending_stage_review
    if (
        thread.task != "datamodel"
        or thread.status != "needs_review"
        or gate is None
        or thread.current_draft is not None
        or thread.current_attempt_id != gate.attempt_id
    ):
        raise ThreadConflict("thread has no pending stage review", thread)
    prepared = await repository.prepared_for(thread)
    if not isinstance(prepared, PreparedModellingRun):
        raise IntegrityViolation("pending stage review has no frozen modelling attempt")
    work = thread.require_work()
    leaves = await service.queue.checkpoints(thread_id, scope, gate.attempt_id)
    if (
        not leaves
        or leaves[-1].checkpoint_sha256 != gate.checkpoint_sha256
        or leaves[-1].stage.stage_id != gate.stage_id
        or work.checkpoint_head is None
        or work.checkpoint_head.item_id != gate.checkpoint_item_id
    ):
        raise IntegrityViolation("pending review differs from its saved checkpoint")
    with stored_data_errors():
        prompt_set = prepared_prompt_set(prepared)
        stages = prompt_set.stages
        restored = restore_checkpoint_prefix(
            prepared,
            prompt_set,
            stages,
            run_id=gate.attempt_id,
            leaves=leaves,
        )
    stage = next((item for item in stages if item.id == gate.stage_id), None)
    if stage is None or not stage.review_after:
        raise IntegrityViolation("pending review stage differs from its frozen recipe")
    bindings = stage.inputs or {producer: producer for producer in stage.depends_on}
    bound_inputs: list[dict[str, Any]] = []
    for port, producer_id in bindings.items():
        value = restored.artifacts.get(producer_id)
        if value is None:
            raise IntegrityViolation("pending review has an incomplete bound input")
        proposal = (
            value.model_dump(mode="json") if isinstance(value, BaseModel) else value
        )
        producer_leaf = next(
            (leaf for leaf in reversed(leaves) if leaf.stage.stage_id == producer_id),
            None,
        )
        kind = (
            "cqs"
            if producer_id == PREPARED_CQS
            else "annotations"
            if isinstance(value, list)
            else producer_leaf.stage.proposal_kind
            if producer_leaf
            else None
        )
        if producer_id.startswith("external."):
            selected = selected_saved_artifact(
                prepared.inputs.reuse.selected_artifacts, producer_id
            )
            reference = bound_artifact_ref(
                prepared.inputs.reuse.selected_artifacts,
                producer_id,
                selected.kind,
                value,
            )
            bound_inputs.append(
                {
                    "port": port,
                    "binding_id": producer_id,
                    **reference.model_dump(mode="json"),
                    "proposal": proposal,
                }
            )
        else:
            bound_inputs.append(
                {
                    "port": port,
                    "producer_id": producer_id,
                    "kind": kind,
                    "sha256": json_sha256(proposal),
                    "proposal": proposal,
                }
            )
    return thread, {
        "gate": gate.model_dump(mode="json"),
        "bound_inputs": bound_inputs,
        "source_refs": [
            {
                "source_id": source.source_id,
                "document": source.document.model_dump(mode="json"),
            }
            for source in prepared.inputs.evidence.sources
        ],
        "annotation_sources": [
            item.model_dump(mode="json")
            for item in prepared.inputs.evidence.annotation_sources
        ]
        if stage.parser == "annotation"
        else [],
        "stage_leaves": [
            leaf.model_dump(mode="json")
            for leaf in leaves
            if leaf.stage.stage_id == stage.id
        ],
    }


async def decide_stage_review(
    service: ThreadService,
    thread_id: str,
    scope: ThreadScope,
    *,
    operation_id: str,
    request: StageReviewRequest,
) -> ThreadRecord:
    """Record one workflow-only decision and either requeue or close the paused attempt."""
    repository = service.repository
    expected_revision = request.expected_revision
    attempt_id, stage_id = request.attempt_id, request.stage_id
    checkpoint_item_id, checkpoint_sha256 = (
        request.checkpoint_item_id,
        request.checkpoint_sha256,
    )
    decision, reason = request.decision, request.reason
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    explanation = reason.strip() if reason is not None else None
    if decision == "changes_requested" and not explanation:
        raise InvalidRequest(
            "explain the requested stage changes",
            code="thread.stage_review.reason_required",
        )
    recorded_request = {
        "expected_revision": expected_revision,
        "attempt_id": attempt_id,
        "stage_id": stage_id,
        "checkpoint_item_id": checkpoint_item_id,
        "checkpoint_sha256": checkpoint_sha256,
        "decision": decision,
        "reason": explanation,
    }
    existing = await repository.item_for(thread, operation_id)
    if existing is not None:
        if (
            existing.type == "stage_review"
            and existing.body.request.model_dump(mode="json") == recorded_request
        ):
            return thread
        raise ThreadConflict("stage review operation ID was reused", thread)
    if thread.revision != expected_revision:
        raise ThreadRevisionConflict("stale thread revision", thread)
    thread, context = await stage_review_context(service, thread_id, scope)
    gate = context["gate"]
    if gate != {
        "attempt_id": attempt_id,
        "stage_id": stage_id,
        "checkpoint_item_id": checkpoint_item_id,
        "checkpoint_sha256": checkpoint_sha256,
    }:
        raise ThreadConflict("stage review selection is stale", thread)
    now = now_utc()
    changes: MongoDocument = {
        "pending_stage_review": None,
        "work.paused_claim_token": None,
    }
    if decision == "continue":
        if (
            thread.require_work().active_seconds_used
            >= service.policy.run_timeout_seconds
        ):
            raise ThreadConflict(
                "modelling run exhausted its active execution time", thread
            )
        transition_status("needs_review", "queued")
        changes.update(
            {
                "status": "queued",
                "work.ready": True,
                "work.not_before": now,
                "work.deadline": now
                + timedelta(seconds=service.policy.rate_limit_deadline_seconds),
            }
        )
    else:
        transition_status("needs_review", "needs_input")
        changes["status"] = "needs_input"
    await repository.record_item(
        thread_id,
        scope,
        item=AuditItem(
            item_id=operation_id,
            kind="stage_review",
            body={"request": recorded_request, "reviewer_id": scope.owner_id},
        ),
        expected_revision=expected_revision,
        changes=changes,
        required={
            "status": "needs_review",
            "current_attempt_id": attempt_id,
            "pending_stage_review": gate,
            "current_draft": None,
            "work.token": None,
            "accept_operation_id": None,
        },
    )
    return await repository.get(thread_id, scope)
