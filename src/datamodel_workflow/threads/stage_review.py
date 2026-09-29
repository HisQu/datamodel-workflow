"""Owner decisions over a paused stage in the existing modelling attempt."""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Literal

from pydantic import BaseModel

from ..content_hash import json_sha256
from ..generation.modelling_checkpoint import restore_checkpoint_prefix
from ..generation.modelling_inputs import PreparedModellingRun
from ..generation.pipelines import resolve_installed_pipeline
from ..generation.prompts import PREPARED_CQS, parse_prompt_set
from ..generation.saved_artifacts import bound_artifact_ref, selected_saved_artifact
from .models import ThreadScope, transition_status
from .prepared import prepared_run
from .queue import now_utc
from .repository import MongoDocument, ThreadConflict
from .service import ThreadService


async def stage_review_context(
    service: ThreadService, thread_id: str, scope: ThreadScope,
) -> tuple[MongoDocument, dict[str, Any]]:
    """Resolve one exact gate and its frozen checkpoint prefix for display or decision."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    gate = thread.get("pending_stage_review")
    if (thread["task"] != "datamodel" or thread["status"] != "needs_review"
            or not isinstance(gate, dict) or thread.get("current_draft") is not None
            or thread.get("current_attempt_id") != gate.get("attempt_id")):
        raise ThreadConflict("thread has no pending stage review", thread)
    prepared = prepared_run(thread["work"]["prepared"])
    if not isinstance(prepared, PreparedModellingRun):
        raise ThreadConflict("pending stage review has no frozen modelling attempt", thread)
    leaves = await service.queue.checkpoints(thread_id, scope, gate["attempt_id"])
    if (not leaves or leaves[-1].checkpoint_sha256 != gate.get("checkpoint_sha256")
            or leaves[-1].stage.stage_id != gate.get("stage_id")
            or thread["work"]["checkpoint_head"]["item_id"] != gate.get("checkpoint_item_id")):
        raise ThreadConflict("pending review differs from its saved checkpoint", thread)
    prompt_set = parse_prompt_set(prepared.prompt_yaml)
    stages = resolve_installed_pipeline(prompt_set, "datamodel")
    restored = restore_checkpoint_prefix(
        prepared, prompt_set, stages, run_id=gate["attempt_id"], leaves=leaves,
    )
    stage = next((item for item in stages if item.id == gate["stage_id"]), None)
    if stage is None or not stage.review_after:
        raise ThreadConflict("pending review stage differs from its frozen recipe", thread)
    bindings = stage.inputs or {producer: producer for producer in stage.depends_on}
    bound_inputs: list[dict[str, Any]] = []
    for port, producer_id in bindings.items():
        value = restored.artifacts.get(producer_id)
        if value is None:
            raise ThreadConflict("pending review has an incomplete bound input", thread)
        proposal = value.model_dump(mode="json") if isinstance(value, BaseModel) else value
        producer_leaf = next((leaf for leaf in reversed(leaves)
                              if leaf.stage.stage_id == producer_id), None)
        kind = ("cqs" if producer_id == PREPARED_CQS else "annotations"
                if isinstance(value, list) else
                producer_leaf.stage.proposal_kind if producer_leaf else None)
        if producer_id.startswith("external."):
            selected = selected_saved_artifact(prepared.inputs.selected_artifacts, producer_id)
            reference = bound_artifact_ref(
                prepared.inputs.selected_artifacts, producer_id, selected.kind, value,
            )
            bound_inputs.append({"port": port, "binding_id": producer_id,
                                 **reference.model_dump(mode="json"), "proposal": proposal})
        else:
            bound_inputs.append({"port": port, "producer_id": producer_id, "kind": kind,
                                 "sha256": json_sha256(proposal), "proposal": proposal})
    return thread, {
        "gate": {key: gate[key] for key in (
            "attempt_id", "stage_id", "checkpoint_item_id", "checkpoint_sha256",
        )},
        "bound_inputs": bound_inputs,
        "source_refs": [{"source_id": source.source_id,
                         "document": source.document.model_dump(mode="json")}
                        for source in prepared.inputs.sources],
        "annotation_sources": [item.model_dump(mode="json")
                               for item in prepared.inputs.annotation_sources]
        if stage.parser == "annotation" else [],
        "stage_leaves": [leaf.model_dump(mode="json") for leaf in leaves
                         if leaf.stage.stage_id == stage.id],
    }


async def decide_stage_review(
    service: ThreadService, thread_id: str, scope: ThreadScope, *,
    expected_revision: int, operation_id: str, attempt_id: str, stage_id: str,
    checkpoint_item_id: str, checkpoint_sha256: str,
    decision: Literal["continue", "changes_requested"], reason: str | None,
) -> MongoDocument:
    """Record one workflow-only decision and either requeue or close the paused attempt."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    explanation = reason.strip() if reason is not None else None
    if decision == "changes_requested" and not explanation:
        raise ValueError("explain the requested stage changes")
    request = {"expected_revision": expected_revision, "attempt_id": attempt_id,
               "stage_id": stage_id, "checkpoint_item_id": checkpoint_item_id,
               "checkpoint_sha256": checkpoint_sha256, "decision": decision,
               "reason": explanation}
    existing = await repository.items.find_one({"thread_id": thread_id,
                                                "item_id": operation_id})
    if existing is not None:
        if existing["type"] == "stage_review" and existing["body"].get("request") == request:
            return thread
        raise ThreadConflict("stage review operation ID was reused", thread)
    if thread["revision"] != expected_revision:
        raise ThreadConflict("stale thread revision", thread)
    thread, context = await stage_review_context(service, thread_id, scope)
    gate = context["gate"]
    if gate != {"attempt_id": attempt_id, "stage_id": stage_id,
                "checkpoint_item_id": checkpoint_item_id,
                "checkpoint_sha256": checkpoint_sha256}:
        raise ThreadConflict("stage review selection is stale", thread)
    now = now_utc()
    changes: MongoDocument = {"pending_stage_review": None,
                              "work.paused_claim_token": None}
    if decision == "continue":
        if thread["work"].get("active_seconds_used", 0) >= service.policy.run_timeout_seconds:
            raise ThreadConflict("modelling run exhausted its active execution time", thread)
        transition_status("needs_review", "queued")
        changes.update({
            "status": "queued", "work.ready": True, "work.not_before": now,
            "work.deadline": now + timedelta(seconds=service.policy.rate_limit_deadline_seconds),
        })
    else:
        transition_status("needs_review", "needs_input")
        changes["status"] = "needs_input"
    await repository._record(
        thread_id, scope, item_id=operation_id, kind="stage_review",
        body={"request": request, "reviewer_id": scope.owner_id},
        expected_revision=expected_revision, changes=changes,
        required={"status": "needs_review", "current_attempt_id": attempt_id,
                  "pending_stage_review": gate, "current_draft": None,
                  "work.token": None, "accept_operation_id": None},
    )
    return await repository.get(thread_id, scope)
