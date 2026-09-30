"""Pure, bounded effective context derived from immutable thread audit items.

Only messages selected by an attempt become active instructions. Unselected notes
remain pending and provider transcripts never acquire instructional authority.
"""

from __future__ import annotations

from ..errors import IntegrityViolation, InvalidRequest, stored_data_errors

import json
from typing import Any, cast
from collections.abc import Sequence

from ..generation.pipelines import (
    INDEPENDENT_ARTIFACT_PARSERS, IndependentArtifactKind,
    terminal_artifact_stage_id, terminal_model_stage_ids,
)
from .history import audit_modelling_run
from .context_items import ContextAuditFacts
from .models import Attempt
from .records import ThreadRecord



def _proposal(
    content: dict[str, Any], kind: str, stage_id: str,
) -> dict[str, Any] | None:
    for stage in reversed(content.get("stages", ())):
        if stage.get("stage_id") == stage_id and stage.get("proposal_kind") == kind and isinstance(
            stage.get("proposal"), dict
        ):
            return cast(dict[str, Any], stage["proposal"])
    return None


def _instruction_context(
    thread: ThreadRecord, initial: ContextAuditFacts, inherited: dict[str, Any] | None,
    ordered: list[ContextAuditFacts], by_id: dict[str, ContextAuditFacts],
    selected_message_id: str | None,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    """Keep selected corrections in audit order and retain unselected notes separately."""
    original = (
        inherited["original_intent"]
        if inherited
        else {
            "thread_id": thread.thread_id,
            "item_id": initial.item_id,
            "text": initial.body["text"],
        }
    )
    active = list(inherited.get("active_corrections", ())) if inherited else []
    active_ids = {(entry["thread_id"], entry["item_id"]) for entry in active}
    selected_ids = [
        message_id
        for item in ordered
        if item.type == "attempt"
        for message_id in item.body.get("intent_item_ids", ())
    ]
    if selected_message_id is not None:
        selected_ids.append(selected_message_id)
    for message_id in selected_ids:
        if message_id == initial.item_id:
            continue
        message = by_id.get(message_id)
        if message is None or message.type != "user_message":
            raise IntegrityViolation("selected correction audit is missing")
        ref = (thread.thread_id, message_id)
        if ref not in active_ids:
            active.append(
                {
                    "thread_id": ref[0],
                    "item_id": ref[1],
                    "text": message.body["text"],
                }
            )
            active_ids.add(ref)
    pending = list(inherited.get("pending_notes", ())) if inherited else []
    pending.extend(
        {
            "thread_id": thread.thread_id,
            "item_id": item.item_id,
            "text": item.body["text"],
        }
        for item in ordered
        if item.type == "user_message"
        and item.item_id != initial.item_id
        and (thread.thread_id, item.item_id) not in active_ids
    )
    pending = [
        entry
        for entry in pending
        if (entry["thread_id"], entry["item_id"]) not in active_ids
    ]
    return original, active, pending


def _draft_stage_selection(
    content: dict[str, Any] | None, draft: ContextAuditFacts | None,
    by_id: dict[str, ContextAuditFacts],
) -> tuple[tuple[str, str] | None, str | None, str | None, IndependentArtifactKind | None]:
    """Check terminal selection against recorded facts, never the live recipe resolver."""
    selection: tuple[str, str] | None = None
    selected_cq_id: str | None = None
    selected_artifact_id: str | None = None
    artifact_kind: IndependentArtifactKind | None = None
    if content and draft and content.get("kind") in {
        "datamodel", "cqs", *INDEPENDENT_ARTIFACT_PARSERS,
    }:
        selected_attempt_id = draft.body.get("attempt_id")
        selected_attempt = by_id.get(selected_attempt_id) if isinstance(selected_attempt_id, str) else None
        prepared = (selected_attempt.body.get("prepared")
                    if selected_attempt and selected_attempt.type == "attempt" else None)
        if isinstance(prepared, dict) and prepared.get("kind") == "datamodel":
            workflow = None
            if prepared.get("resolved_workflow") is not None:
                with stored_data_errors():
                    recorded_workflow = audit_modelling_run(prepared).resolved_workflow
                    if recorded_workflow is not None and recorded_workflow.prompt_set.schema_version == 2:
                        workflow = recorded_workflow
            if content.get("kind") == "cqs":
                selected_cq_id = content.get("selected_cq_stage_id")
                if workflow is not None and selected_cq_id != terminal_artifact_stage_id(workflow, "cq"):
                    raise IntegrityViolation("CQ draft differs from its frozen terminal stage")
            elif content.get("kind") in INDEPENDENT_ARTIFACT_PARSERS:
                artifact_kind = content["kind"]
                selected_artifact_id = content.get("selected_artifact_stage_id")
                terminal_kind = INDEPENDENT_ARTIFACT_PARSERS[artifact_kind]
                if (workflow is not None
                        and selected_artifact_id != terminal_artifact_stage_id(workflow, terminal_kind)):
                    raise IntegrityViolation("artifact draft differs from its frozen terminal stage")
            else:
                if workflow is not None:
                    selection = terminal_model_stage_ids(workflow)
                elif (isinstance(content.get("selected_plan_stage_id"), str)
                      and isinstance(content.get("selected_model_stage_id"), str)):
                    # Historical output selection IDs are recorded facts, not a
                    # license to infer execution bindings from today's resolver.
                    selection = (content["selected_plan_stage_id"], content["selected_model_stage_id"])
        else:
            raise IntegrityViolation("modelling draft lacks its frozen recipe")
    return selection, selected_cq_id, selected_artifact_id, artifact_kind


def _draft_proposals(
    content: dict[str, Any] | None, draft: ContextAuditFacts | None,
    by_id: dict[str, ContextAuditFacts],
) -> dict[str, Any]:
    selection, selected_cq_id, selected_artifact_id, artifact_kind = _draft_stage_selection(
        content, draft, by_id,
    )
    plan = _proposal(content, "plan", selection[0]) if content and selection else None
    model = _proposal(content, "model", selection[1]) if content and selection else None
    cq_stage = next((stage for stage in content.get("stages", ())
                     if stage.get("stage_id") == selected_cq_id), None) if content and selected_cq_id else None
    cqs = (_proposal(content, "cq", selected_cq_id)
           if isinstance(content, dict) and selected_cq_id is not None
           and cq_stage and cq_stage.get("report", {}).get("valid") is True else None)
    artifact_stage = next((stage for stage in content.get("stages", ())
                           if stage.get("stage_id") == selected_artifact_id), None
                          ) if content and selected_artifact_id else None
    artifact = (_proposal(content, artifact_kind, selected_artifact_id)
                if isinstance(content, dict) and artifact_kind is not None
                and selected_artifact_id is not None and artifact_stage
                and artifact_stage.get("report", {}).get("valid") is True else None)
    if selection and content and content.get("status") == "proposed" and (plan is None or model is None):
        raise IntegrityViolation("modelling draft lacks its bound terminal model and plan")
    if selected_cq_id and content and content.get("status") == "proposed" and cqs is None:
        raise IntegrityViolation("CQ draft lacks its bound terminal question collection")
    if selected_artifact_id and content and content.get("status") == "proposed" and artifact is None:
        raise IntegrityViolation("artifact draft lacks its bound terminal proposal")
    return {"plan": plan, "model": model, "cqs": cqs,
            "artifact_kind": artifact_kind, "artifact": artifact}


def _question_proposal(proposals: dict[str, Any] | None) -> dict[str, Any] | None:
    """Project questions without duplicating an independent plan in saved context."""
    if not proposals:
        return None
    return cast(dict[str, Any] | None, proposals.get("cqs") or proposals.get("plan") or (
        proposals.get("artifact") if proposals.get("artifact_kind") == "plan" else None
    ))


def carry_forward(
    thread: ThreadRecord,
    items: Sequence[ContextAuditFacts],
    *,
    selected_message_id: str | None = None,
) -> dict[str, Any]:
    """Project one thread's audit into instructions, review state and frozen refs.

    ``selected_message_id`` is the explicit new correction for the next attempt;
    compaction and cross-thread continuation call this same function without it.
    """
    history = sorted(items, key=lambda item: item.sequence)
    by_id = {item.item_id: item for item in history}
    initial = by_id.get(f"{thread.thread_id}:initial")
    checkpoint = next(
        (
            item
            for item in reversed(history)
            if item.type in {"carry_forward", "compaction"}
        ),
        None,
    )
    inherited = checkpoint.body["context"] if checkpoint else None
    ordered = [
        item
        for item in history
        if checkpoint is None or item.sequence > checkpoint.sequence
    ]
    if initial is None or initial.type != "user_message":
        raise IntegrityViolation("original intent audit is missing")
    original, active, pending = _instruction_context(
        thread, initial, inherited, ordered, by_id, selected_message_id,
    )
    current = thread.current_draft
    draft = by_id.get(current.item_id) if current else None
    if current and (draft is None or draft.type != "draft"):
        raise IntegrityViolation("current draft audit is missing")
    if draft:
        assert current is not None
    content = draft.body["content"] if draft else None
    proposals = _draft_proposals(content, draft, by_id)
    plan, model, cqs = proposals["plan"], proposals["model"], proposals["cqs"]
    artifact_kind, artifact = proposals["artifact_kind"], proposals["artifact"]
    attempt = by_id.get(thread.current_attempt_id) if thread.current_attempt_id is not None else None
    if thread.current_attempt_id and (
        attempt is None or attempt.type != "attempt"
    ):
        raise IntegrityViolation("current attempt audit is missing")
    changes = (
        content.get("cq_changes", ())
        if content
        else (inherited.get("cq_changes", ()) if inherited else ())
    )
    current_revision = current.revision if current is not None else None
    reviewed = [
        item
        for item in ordered
        if item.type in {"model_review", "cq_review", "artifact_review"}
        and draft
        and item.body.get("draft_item_id") == draft.item_id
        and item.body.get("draft_revision") == current_revision
    ]
    source_refs = (
        attempt.body.get("documents", ())
        if attempt
        else inherited.get("source_refs", ())
        if inherited
        else [document.model_dump(mode="json") for document in thread.documents]
    )
    prior = inherited.get("current_draft") if inherited else None
    frozen_prior = (thread.work.prepared if thread.work else {}).get("inputs", {}).get(
        "prior_proposal"
    )
    prior_draft = inherited.get("prior_draft") if inherited else None
    if isinstance(frozen_prior, dict):
        parts = str(frozen_prior.get("artifact_ref", "")).rsplit("/", 2)
        if len(parts) == 3 and parts[2].isdigit():
            prior_draft = {"thread_id": parts[0], "item_id": parts[1],
                           "revision": int(parts[2]), "plan": frozen_prior.get("plan"),
                           "model": frozen_prior.get("model"), "cqs": frozen_prior.get("cqs"),
                           "artifact_kind": frozen_prior.get("artifact_kind"),
                           "artifact": frozen_prior.get("artifact"),
                           "review": None}
    question_plan = _question_proposal(proposals) or _question_proposal(prior_draft)
    question_model = None if cqs or artifact_kind else model or (prior_draft or {}).get("model")
    questions = question_plan.get("questions", ()) if question_plan else ()
    query_ids = ({query["question_id"] for query in question_model.get("queries", ())}
                 if question_model else set())
    draft_ref = (
        {
            "thread_id": thread.thread_id,
            "item_id": draft.item_id,
            "revision": current.revision if current is not None else None,
            "plan": plan,
            "model": model,
            "cqs": cqs,
            "artifact_kind": artifact_kind,
            "artifact": artifact,
            "review": reviewed[-1].body["decision"]
            if reviewed
            else prior.get("review")
            if prior and prior["item_id"] == draft.item_id
            else None,
        }
        if draft
        else prior
    )
    lineage = list(inherited.get("lineage", ())) if inherited else []
    if checkpoint and checkpoint.type == "carry_forward":
        lineage.append(
            {
                "thread_id": thread.thread_id,
                "item_id": checkpoint.item_id,
            }
        )
    context = {
        "schema_version": 1,
        "project_id": thread.project_id,
        "owner_id": thread.owner_id,
        "branch": thread.branch,
        "task": thread.task,
        "original_intent": original,
        "active_corrections": active,
        "pending_notes": pending,
        "current_draft": draft_ref,
        "prior_draft": prior_draft,
        "questions": (
            [
                {
                    "question": question,
                    "status": "linked_unassessed"
                    if question["id"] in query_ids
                    else "unlinked_unassessed",
                }
                for question in questions
            ]
            if question_plan
            else inherited.get("questions", ())
            if inherited
            else ()
        ),
        "unresolved": question_plan.get("unresolved", ())
        if question_plan
        else inherited.get("unresolved", ())
        if inherited
        else (),
        "cq_changes": changes,
        "source_refs": source_refs,
        "frozen_attempt": {name: attempt.body[name] for name in Attempt.model_fields
                           if name in attempt.body}
        if attempt
        else inherited.get("frozen_attempt")
        if inherited
        else None,
        "lineage": lineage,
        "extraction_exception": inherited.get("extraction_exception") if inherited else None,
    }
    if len(json.dumps(context, ensure_ascii=False).encode("utf-8")) > 8_000_000:
        raise InvalidRequest("effective context exceeds the carry-forward size limit", code="thread.continuation.context_limit")
    return context
