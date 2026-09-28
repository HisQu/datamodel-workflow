"""Explicit modelling turns and review receipts over the shared thread repository."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal
from uuid import uuid4

from ..content_hash import json_sha256
from ..generation.modelling import (
    PreparedModellingRun,
    PriorModellingProposal,
    SelectedCQs,
    prepare_modelling,
)
from ..generation.modelling_output import ModellingOutput, selected_cq_proposal
from ..generation.stages.modelling import CQProposal, ModelProposal, PlanProposal
from .carry_forward import carry_forward
from .context_items import context_items
from .cq_decisions import load_cq_decision_item, selected_cqs_from_item
from .extraction_handoff import render_exception_diagnostic
from .models import ThreadScope, may_reselect_after_connection_failure
from .prepared import make_attempt, prepared_documents, prepared_payload, prepared_run
from .repository import MongoDocument, ThreadConflict
from .service import ThreadService


@dataclass(frozen=True)
class ModellingTurn:
    thread: MongoDocument
    intent: str
    correction: str | None
    prior: PriorModellingProposal | None
    selected_cqs: SelectedCQs | None = None


def _prior_proposal(draft: dict[str, Any]) -> PriorModellingProposal:
    return PriorModellingProposal(
        artifact_ref=f"{draft['thread_id']}/{draft['item_id']}/{draft['revision']}",
        cqs=CQProposal.model_validate_json(json.dumps(draft["cqs"])) if draft.get("cqs") else None,
        plan=PlanProposal.model_validate_json(json.dumps(draft["plan"])) if draft.get("plan") else None,
        model=ModelProposal.model_validate_json(json.dumps(draft["model"])) if draft.get("model") else None,
    )


async def modelling_context(
    service: ThreadService,
    thread_id: str,
    scope: ThreadScope,
    *,
    expected_revision: int,
    intent_item_id: str,
    prior_draft_item_id: str | None,
    cq_decision_item_id: str | None = None,
) -> ModellingTurn:
    """Resolve only explicitly selected owner-scoped messages/artifacts, never all history."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    if thread["revision"] != expected_revision:
        raise ThreadConflict("stale thread revision", thread)
    if thread["task"] != "datamodel" or thread["status"] not in {
        "needs_input",
        "needs_review",
        "failed",
    }:
        raise ThreadConflict("this thread cannot start a modelling turn", thread)
    decision = await load_cq_decision_item(
        service, thread_id, scope, cq_decision_item_id, branch=thread["branch"],
    ) if cq_decision_item_id is not None else None
    selected_cqs = selected_cqs_from_item(decision) if decision is not None else None
    message = await repository.items.find_one(
        {
            "thread_id": thread_id,
            "item_id": intent_item_id,
            "type": "user_message",
        }
    )
    if message is None:
        raise ValueError("select a saved message from this thread")
    text = str(message["body"]["text"])
    items = await context_items(
        repository, thread, scope, selected_message_id=intent_item_id
    )
    context = carry_forward(thread, items, selected_message_id=intent_item_id)
    corrections = "\n\n".join(entry["text"] for entry in context["active_corrections"])
    instruction_sequence = message["sequence"]
    if decision is not None:
        corrections = "\n\n".join(filter(None, (corrections, decision["body"]["request"]["reason"])))
        instruction_sequence = max(instruction_sequence, decision["sequence"])
    exception = context.get("extraction_exception")
    if exception is not None:
        corrections = "\n\n".join(filter(None, (render_exception_diagnostic(exception), corrections)))
    if len(corrections) > 16_000:
        raise ValueError("active corrections exceed the modelling input limit")
    if not thread.get("work"):
        if prior_draft_item_id is not None:
            raise ValueError("first modelling turn cannot reference a prior draft")
        inherited = context["current_draft"] or context["prior_draft"]
        if inherited is not None:
            correction = corrections or "Continue the carried-forward draft."
            prior = _prior_proposal(inherited)
            return ModellingTurn(thread, context["original_intent"]["text"], correction, prior, selected_cqs)
        if context["lineage"]:
            return ModellingTurn(thread, context["original_intent"]["text"], corrections or None, None, selected_cqs)
        return ModellingTurn(thread, text, None, None, selected_cqs)
    previous = prepared_run(thread["work"]["prepared"])
    if not isinstance(previous, PreparedModellingRun):
        raise ThreadConflict("prior run is not a modelling proposal", thread)
    current = thread.get("current_draft")
    if not current:
        if prior_draft_item_id is not None:
            raise ThreadConflict("there is no current draft to revise", thread)
        attempt = await repository.items.find_one(
            {
                "thread_id": thread_id,
                "item_id": thread["current_attempt_id"],
                "type": "attempt",
            }
        )
        if attempt is None or (instruction_sequence <= attempt["sequence"]
                               and not may_reselect_after_connection_failure(thread)):
            raise ValueError(
                "save a new instruction after the failed attempt, or retry it"
            )
        return ModellingTurn(
            thread,
            previous.inputs.intent,
            corrections or None,
            previous.inputs.prior_proposal,
            selected_cqs,
        )
    if current["item_id"] != prior_draft_item_id:
        raise ThreadConflict(
            "select the current draft to revise, or retry the frozen attempt", thread
        )
    item = await repository.items.find_one(
        {
            "thread_id": thread_id,
            "item_id": prior_draft_item_id,
            "type": "draft",
        }
    )
    if item is None:
        raise ThreadConflict("prior draft audit is incomplete", thread)
    if instruction_sequence <= item["sequence"]:
        raise ValueError(
            "save a correction after the selected draft before revising it"
        )
    draft = context["current_draft"]
    if draft is None:
        raise ThreadConflict("current draft projection is missing", thread)
    prior = _prior_proposal(draft)
    return ModellingTurn(thread, previous.inputs.intent, corrections, prior, selected_cqs)


def bind_modelling_turn(
    prepared: PreparedModellingRun, *, correction: str | None,
    prior: PriorModellingProposal | None,
) -> PreparedModellingRun:
    """Freeze the exact review context consumed by preview and queued execution."""
    return prepare_modelling(
        prepared.inputs.model_copy(update={"correction": correction, "prior_proposal": prior}),
        prompt_yaml=prepared.prompt_yaml, source=prepared.prompt_source,
    )


async def enqueue_modelling(
    service: ThreadService, thread_id: str, scope: ThreadScope, *,
    prepared: PreparedModellingRun, expected_revision: int, intent_item_id: str,
) -> MongoDocument:
    thread = await service.repository.get(thread_id, scope)
    if (prepared.inputs.project_id != scope.project_id
            or prepared.inputs.branch != thread["branch"]):
        raise ValueError("prepared model belongs to another project or branch")
    if any(doc.model_dump(mode="json") not in thread["documents"]
           for doc in prepared_documents(prepared)):
        raise ThreadConflict("source changed since the thread linked it", thread)
    await service.queue.enqueue(
        thread_id, scope, make_attempt(prepared, (intent_item_id,)),
        prepared_payload(prepared), expected_revision, policy=service.policy,
    )
    return await service.repository.get(thread_id, scope)


async def continue_modelling(
    service: ThreadService, thread_id: str, scope: ThreadScope, expected_revision: int,
) -> MongoDocument:
    repository = service.repository
    thread = await repository.get(thread_id, scope)
    if thread["task"] != "datamodel" or thread["status"] not in {
        "accepted", "discarded", "cancelled",
    }:
        raise ThreadConflict("only a closed modelling thread needs continuing", thread)
    await repository._record(
        thread_id, scope, item_id=uuid4().hex, kind="status",
        body={"from": thread["status"], "to": "needs_input", "reason": "owner_continue"},
        expected_revision=expected_revision, changes={"status": "needs_input"},
        required={"task": "datamodel", "status": thread["status"], "accept_operation_id": None},
    )
    return await repository.get(thread_id, scope)


async def review_modelling(
    service: ThreadService, thread_id: str, scope: ThreadScope, *,
    expected_revision: int, draft_item_id: str, draft_revision: int,
    decision: Literal["reviewed", "changes_requested"],
) -> MongoDocument:
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    current = {"item_id": draft_item_id, "revision": draft_revision}
    if (thread["task"] != "datamodel" or thread.get("current_draft") != current
            or thread["status"] not in {"needs_input", "needs_review"}):
        raise ThreadConflict("review must select the current modelling draft", thread)
    item = await repository.items.find_one({
        "thread_id": thread_id, "item_id": draft_item_id, "type": "draft",
        "body.revision": draft_revision,
    })
    if item is None:
        raise ThreadConflict("draft audit is incomplete", thread)
    content = item["body"]["content"]
    prepared = prepared_run(thread["work"]["prepared"])
    kind = content.get("kind")
    if kind not in {"datamodel", "cqs"}:
        raise ThreadConflict("saved draft is not a modelling or CQ proposal", thread)
    review_kind = "cq_review" if kind == "cqs" else "model_review"
    if await repository.items.find_one({
        "thread_id": thread_id, "type": review_kind, "body.draft_item_id": draft_item_id,
    }):
        raise ThreadConflict("this draft already has a review decision; create a new revision", thread)
    if (not isinstance(prepared, PreparedModellingRun)
            or item["body"]["attempt_id"] != thread["current_attempt_id"]
            or content.get("input_sha256") != prepared.input_sha256
            or content.get("prompt_sha256") != prepared.prompt_sha256):
        raise ThreadConflict("draft identities differ from the current prepared run", thread)
    if decision == "reviewed" and content.get("report", {}).get("valid") is not True:
        raise ThreadConflict("resolve the technical validation failures before review", thread)
    cq_identity = {}
    if kind == "cqs":
        output = ModellingOutput.model_validate_json(json.dumps(content))
        proposal = selected_cq_proposal(prepared, output)
        if decision == "reviewed" and proposal is None:
            raise ThreadConflict("CQ draft lacks a valid bound terminal proposal", thread)
        cq_identity = {"cq_stage_id": output.selected_cq_stage_id,
                       "output_sha256": json_sha256(content)}
        if proposal is not None:
            cq_identity["cq_sha256"] = json_sha256(proposal.model_dump(mode="json"))
    # This receipt records the owner's interpretation. It never publishes files or
    # inserts a single-document annotation into the accepted-example collection.
    await repository._record(
        thread_id, scope, item_id=uuid4().hex, kind=review_kind,
        body={"draft_item_id": draft_item_id, "draft_revision": draft_revision,
              "decision": decision, "input_sha256": content["input_sha256"],
              "prompt_sha256": content["prompt_sha256"], "reviewer_id": scope.owner_id,
              **cq_identity},
        expected_revision=expected_revision,
        changes={"status": "accepted" if decision == "reviewed" else "needs_input"},
        required={"current_draft": current, "status": thread["status"],
                  "task": "datamodel", "accept_operation_id": None},
    )
    return await repository.get(thread_id, scope)
