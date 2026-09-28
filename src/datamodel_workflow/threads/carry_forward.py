"""Pure, bounded effective context derived from immutable thread audit items.

Only messages selected by an attempt become active instructions. Unselected notes
remain pending and provider transcripts never acquire instructional authority.
"""

from __future__ import annotations

import json
from typing import Any, Literal, cast

from ..generation.pipelines import terminal_artifact_stage_id, terminal_model_stage_ids
from .models import Attempt

Item = dict[str, Any]


def _proposal(
    content: dict[str, Any], kind: str, stage_id: str,
) -> dict[str, Any] | None:
    for stage in reversed(content.get("stages", ())):
        if stage.get("stage_id") == stage_id and stage.get("proposal_kind") == kind and isinstance(
            stage.get("proposal"), dict
        ):
            return cast(dict[str, Any], stage["proposal"])
    return None


def carry_forward(
    thread: Item,
    items: list[Item],
    *,
    selected_message_id: str | None = None,
) -> dict[str, Any]:
    """Project one thread's audit into instructions, review state and frozen refs.

    ``selected_message_id`` is the explicit new correction for the next attempt;
    compaction and cross-thread continuation call this same function without it.
    """
    history = sorted(items, key=lambda item: item["sequence"])
    by_id = {item["item_id"]: item for item in history}
    initial = by_id.get(f"{thread['_id']}:initial")
    checkpoint = next(
        (
            item
            for item in reversed(history)
            if item["type"] in {"carry_forward", "compaction"}
        ),
        None,
    )
    inherited = checkpoint["body"]["context"] if checkpoint else None
    ordered = [
        item
        for item in history
        if checkpoint is None or item["sequence"] > checkpoint["sequence"]
    ]
    if initial is None or initial["type"] != "user_message":
        raise ValueError("original intent audit is missing")
    original = (
        inherited["original_intent"]
        if inherited
        else {
            "thread_id": thread["_id"],
            "item_id": initial["item_id"],
            "text": initial["body"]["text"],
        }
    )
    active = list(inherited.get("active_corrections", ())) if inherited else []
    active_ids = {(entry["thread_id"], entry["item_id"]) for entry in active}
    selected_ids = [
        message_id
        for item in ordered
        if item["type"] == "attempt"
        for message_id in item["body"].get("intent_item_ids", ())
    ]
    if selected_message_id is not None:
        selected_ids.append(selected_message_id)
    for message_id in selected_ids:
        if message_id == initial["item_id"]:
            continue
        message = by_id.get(message_id)
        if message is None or message["type"] != "user_message":
            raise ValueError("selected correction audit is missing")
        ref = (thread["_id"], message_id)
        if ref not in active_ids:
            active.append(
                {
                    "thread_id": ref[0],
                    "item_id": ref[1],
                    "text": message["body"]["text"],
                }
            )
            active_ids.add(ref)
    pending = list(inherited.get("pending_notes", ())) if inherited else []
    pending.extend(
        {
            "thread_id": thread["_id"],
            "item_id": item["item_id"],
            "text": item["body"]["text"],
        }
        for item in ordered
        if item["type"] == "user_message"
        and item["item_id"] != initial["item_id"]
        and (thread["_id"], item["item_id"]) not in active_ids
    )
    pending = [
        entry
        for entry in pending
        if (entry["thread_id"], entry["item_id"]) not in active_ids
    ]
    current = thread.get("current_draft")
    draft = by_id.get(current["item_id"]) if current else None
    if current and (draft is None or draft["type"] != "draft"):
        raise ValueError("current draft audit is missing")
    if draft:
        assert current is not None
    content = draft["body"]["content"] if draft else None
    selection: tuple[str, str] | None = None
    selected_cq_id: str | None = None
    selected_artifact_id: str | None = None
    artifact_kind: Literal["tbox", "abox", "shacl", "verification", "assessment"] | None = None
    if content and draft and content.get("kind") in {
        "datamodel", "cqs", "tbox", "abox", "shacl", "verification", "assessment",
    }:
        selected_attempt = by_id.get(draft["body"].get("attempt_id"))
        prepared = (selected_attempt["body"].get("prepared")
                    if selected_attempt and selected_attempt.get("type") == "attempt" else None)
        if isinstance(prepared, dict) and prepared.get("kind") == "datamodel":
            prompt_yaml = prepared.get("prompt_yaml")
            if not isinstance(prompt_yaml, str):
                raise ValueError("modelling draft lacks its frozen recipe")
            if content.get("kind") == "cqs":
                selected_cq_id = content.get("selected_cq_stage_id")
                if selected_cq_id != terminal_artifact_stage_id(prompt_yaml, "cq"):
                    raise ValueError("CQ draft differs from its frozen terminal stage")
            elif content.get("kind") in {"tbox", "abox", "shacl", "verification", "assessment"}:
                artifact_kind = content["kind"]
                selected_artifact_id = content.get("selected_artifact_stage_id")
                terminal_kind: Literal["tbox", "abox", "shacl", "verify_abox", "ai_review"] = (
                    "verify_abox" if artifact_kind == "verification" else
                    "ai_review" if artifact_kind == "assessment" else artifact_kind
                )
                if selected_artifact_id != terminal_artifact_stage_id(prompt_yaml, terminal_kind):
                    raise ValueError("artifact draft differs from its frozen terminal stage")
            else:
                selection = terminal_model_stage_ids(prompt_yaml)
        else:
            raise ValueError("modelling draft lacks its frozen recipe")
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
        raise ValueError("modelling draft lacks its bound terminal model and plan")
    if selected_cq_id and content and content.get("status") == "proposed" and cqs is None:
        raise ValueError("CQ draft lacks its bound terminal question collection")
    if selected_artifact_id and content and content.get("status") == "proposed" and artifact is None:
        raise ValueError("artifact draft lacks its bound terminal proposal")
    attempt = by_id.get(thread.get("current_attempt_id"))
    if thread.get("current_attempt_id") and (
        attempt is None or attempt["type"] != "attempt"
    ):
        raise ValueError("current attempt audit is missing")
    changes = (
        content.get("cq_changes", ())
        if content
        else (inherited.get("cq_changes", ()) if inherited else ())
    )
    current_revision = current["revision"] if current is not None else None
    reviewed = [
        item
        for item in ordered
        if item["type"] in {"model_review", "cq_review", "artifact_review"}
        and draft
        and item["body"].get("draft_item_id") == draft["item_id"]
        and item["body"].get("draft_revision") == current_revision
    ]
    source_refs = (
        attempt["body"].get("documents", ())
        if attempt
        else inherited.get("source_refs", ())
        if inherited
        else thread["documents"]
    )
    prior = inherited.get("current_draft") if inherited else None
    frozen_prior = (thread.get("work") or {}).get("prepared", {}).get("inputs", {}).get(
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
    question_plan = cqs or plan or (prior_draft or {}).get("cqs") or (prior_draft or {}).get("plan")
    question_model = None if cqs or artifact_kind else model or (prior_draft or {}).get("model")
    questions = question_plan.get("questions", ()) if question_plan else ()
    query_ids = ({query["question_id"] for query in question_model.get("queries", ())}
                 if question_model else set())
    draft_ref = (
        {
            "thread_id": thread["_id"],
            "item_id": draft["item_id"],
            "revision": current["revision"] if current is not None else None,
            "plan": plan,
            "model": model,
            "cqs": cqs,
            "artifact_kind": artifact_kind,
            "artifact": artifact,
            "review": reviewed[-1]["body"]["decision"]
            if reviewed
            else prior.get("review")
            if prior and prior["item_id"] == draft["item_id"]
            else None,
        }
        if draft
        else prior
    )
    lineage = list(inherited.get("lineage", ())) if inherited else []
    if checkpoint and checkpoint["type"] == "carry_forward":
        lineage.append(
            {
                "thread_id": thread["_id"],
                "item_id": checkpoint["item_id"],
            }
        )
    context = {
        "schema_version": 1,
        "project_id": thread["project_id"],
        "owner_id": thread["owner_id"],
        "branch": thread["branch"],
        "task": thread["task"],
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
        "frozen_attempt": {name: attempt["body"][name] for name in Attempt.model_fields
                           if name in attempt["body"]}
        if attempt
        else inherited.get("frozen_attempt")
        if inherited
        else None,
        "lineage": lineage,
        "extraction_exception": inherited.get("extraction_exception") if inherited else None,
    }
    if len(json.dumps(context, ensure_ascii=False).encode("utf-8")) > 8_000_000:
        raise ValueError("effective context exceeds the carry-forward size limit")
    return context
