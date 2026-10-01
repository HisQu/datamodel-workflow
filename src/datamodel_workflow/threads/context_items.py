"""Typed bounded audit projections used by the pure carry-forward projector."""

from __future__ import annotations

import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from datamodel_workflow.core.errors import IntegrityViolation, stored_data_errors
from ..generation.modelling import PreparedModellingRun
from ..generation.modelling_inputs import PriorModellingProposal
from ..generation.saved_artifacts import selected_saved_artifact
from ..generation.stages.modelling import PlanProposal
from ..generation.pipelines import (
    INDEPENDENT_ARTIFACT_PARSERS,
    terminal_artifact_stage_id,
    terminal_model_stage_ids,
)
from datamodel_workflow.core.text_references import ReferenceId
from .context_models import CarryContext
from .item_bodies import DraftBody, UserMessageBody
from datamodel_workflow.threads.models import Attempt
from datamodel_workflow.core.scopes import ThreadScope
from .prepared import PreparedWork
from .records import ThreadRecord
from .repository import MongoDocument, ThreadConflict, ThreadRepository


class ContextProjection(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="ignore")
    item_id: ReferenceId
    sequence: int = Field(ge=1)


class ContextPreparation(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")
    model_stages: tuple[str, str] | None = None
    bound_plan: PlanProposal | None = None
    terminal_artifacts: tuple[tuple[str, str], ...] = ()
    prior_proposal: PriorModellingProposal | None = None


class ContextAttemptBody(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="ignore")
    intent_item_ids: tuple[ReferenceId, ...] = ()


class ContextReviewBody(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="ignore")
    draft_item_id: ReferenceId
    draft_revision: int = Field(ge=1)
    decision: Literal["reviewed", "changes_requested"]


class ContextCheckpointBody(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="ignore")
    context: CarryContext


class ContextMessageItem(ContextProjection):
    type: Literal["user_message"]
    body: UserMessageBody


class ContextAttemptItem(ContextProjection):
    type: Literal["attempt"]
    body: ContextAttemptBody
    frozen_attempt: Attempt | None = None
    preparation: ContextPreparation | None = None


class ContextDraftItem(ContextProjection):
    type: Literal["draft"]
    body: DraftBody


class ContextReviewItem(ContextProjection):
    type: Literal["model_review", "cq_review", "artifact_review"]
    body: ContextReviewBody


class ContextCheckpointItem(ContextProjection):
    type: Literal["carry_forward", "compaction"]
    body: ContextCheckpointBody


ContextAuditItem = Annotated[
    ContextMessageItem
    | ContextAttemptItem
    | ContextDraftItem
    | ContextReviewItem
    | ContextCheckpointItem,
    Field(discriminator="type"),
]
ContextAuditFacts = ContextAuditItem
_CONTEXT_CODEC: TypeAdapter[ContextAuditItem] = TypeAdapter(ContextAuditItem)


def context_audit_item(value: MongoDocument) -> ContextAuditItem:
    """Decode this deliberately partial query contract at its sole boundary."""
    with stored_data_errors():
        return _CONTEXT_CODEC.validate_json(json.dumps(value, default=str))


async def _selected_corrections(
    repository: ThreadRepository,
    thread_id: str,
    items: list[ContextAuditItem],
    selected_message_id: str | None,
) -> list[ContextAuditItem]:
    """Recover referenced instructions that predate the bounded checkpoint window."""
    present = {item.item_id for item in items}
    selected_ids = {
        message_id
        for item in items
        if item.type == "attempt"
        for message_id in item.body.intent_item_ids
    }
    if selected_message_id is not None:
        selected_ids.add(selected_message_id)
    missing = selected_ids - present
    if not missing:
        return []
    documents: list[MongoDocument] = await repository.items.find(
        {
            "thread_id": thread_id,
            "item_id": {"$in": list(missing)},
            "type": "user_message",
        },
        {"item_id": 1, "sequence": 1, "type": 1, "body.text": 1},
    ).to_list(len(missing))
    messages = [context_audit_item(document) for document in documents]
    if {message.item_id for message in messages} != missing:
        raise IntegrityViolation("selected correction audit is missing")
    return messages


async def context_items(
    repository: ThreadRepository,
    thread: ThreadRecord,
    scope: ThreadScope,
    *,
    selected_message_id: str | None = None,
) -> list[ContextAuditItem]:
    thread_id = thread.thread_id
    first_document = await repository.items.find_one(
        {
            "thread_id": thread_id,
            "item_id": f"{thread_id}:initial",
            "type": "user_message",
        }
    )
    if first_document is None:
        raise IntegrityViolation("original intent audit is missing")
    first = context_audit_item(first_document)
    checkpoint_documents: list[MongoDocument] = (
        await repository.items.find(
            {
                "thread_id": thread_id,
                "type": {"$in": ["compaction", "carry_forward"]},
            }
        )
        .sort("sequence", -1)
        .limit(1)
        .to_list(1)
    )
    checkpoint = (
        context_audit_item(checkpoint_documents[0]) if checkpoint_documents else None
    )
    items = [first, *([checkpoint] if checkpoint else [])]
    after = checkpoint.sequence if checkpoint else first.sequence
    while True:
        page_documents: list[MongoDocument] = (
            await repository.items.find(
                {
                    "thread_id": thread_id,
                    "sequence": {"$gt": after},
                    "type": {
                        "$in": [
                            "user_message",
                            "attempt",
                            "model_review",
                            "cq_review",
                            "artifact_review",
                        ]
                    },
                },
                {
                    "item_id": 1,
                    "sequence": 1,
                    "type": 1,
                    "body.text": 1,
                    "body.intent_item_ids": 1,
                    "body.draft_item_id": 1,
                    "body.draft_revision": 1,
                    "body.decision": 1,
                },
            )
            .sort("sequence", 1)
            .limit(1000)
            .to_list(1000)
        )
        page = [context_audit_item(document) for document in page_documents]
        items.extend(page)
        if len(items) > 100000:
            raise ThreadConflict(
                "effective audit window exceeds 100000 small items", thread
            )
        if len(page) < 1000:
            break
        after = page[-1].sequence
    items.extend(
        await _selected_corrections(repository, thread_id, items, selected_message_id)
    )
    prepared_cache: dict[str, PreparedWork] = {}

    if thread.current_attempt_id is not None:
        items.append(
            await _frozen_attempt(
                repository, thread, thread.current_attempt_id, prepared_cache
            )
        )
    if thread.current_draft is not None:
        item = await repository.item_for(thread, thread.current_draft.item_id)
        if item is None or item.type != "draft":
            raise IntegrityViolation("current draft audit is missing")
        items.append(
            ContextDraftItem(
                type="draft",
                item_id=item.item_id,
                sequence=item.sequence,
                body=item.body,
            )
        )
        if item.body.attempt_id != thread.current_attempt_id:
            items.append(
                await _frozen_attempt(
                    repository, thread, item.body.attempt_id, prepared_cache
                )
            )
    return items


def context_preparation(prepared: PreparedWork) -> ContextPreparation | None:
    preparation = None
    if isinstance(prepared, PreparedModellingRun):
        workflow = prepared.resolved_workflow
        model_stages = (
            terminal_model_stage_ids(workflow)
            if workflow.stages[-1].parser == "model"
            else None
        )
        terminal_parsers: dict[
            str,
            Literal["cq", "plan", "tbox", "abox", "shacl", "verify_abox", "ai_review"],
        ] = {kind: parser for kind, parser in INDEPENDENT_ARTIFACT_PARSERS.items()}
        terminal_parsers["cqs"] = "cq"
        terminals = tuple(
            (kind, terminal_artifact_stage_id(workflow, parser))
            for kind, parser in terminal_parsers.items()
            if workflow.stages[-1].parser == parser
        )
        bound_plan = None
        if model_stages is not None and model_stages[0].startswith("external."):
            selected_plan = selected_saved_artifact(
                prepared.inputs.reuse.selected_artifacts, model_stages[0]
            ).proposal
            if not isinstance(selected_plan, PlanProposal):
                raise IntegrityViolation(
                    "frozen model plan binding has another proposal type"
                )
            bound_plan = selected_plan
        preparation = ContextPreparation(
            model_stages=model_stages,
            bound_plan=bound_plan,
            terminal_artifacts=terminals,
            prior_proposal=prepared.inputs.instruction.prior_proposal,
        )
    return preparation


async def _frozen_attempt(
    repository: ThreadRepository,
    thread: ThreadRecord,
    item_id: str,
    prepared_cache: dict[str, PreparedWork],
) -> ContextAttemptItem:
    item = await repository.item_for(thread, item_id)
    if item is None or item.type != "attempt":
        raise IntegrityViolation("current frozen attempt audit is missing")
    if item_id not in prepared_cache:
        prepared_cache[item_id] = await repository.prepared_for(thread, item_id)
    prepared = prepared_cache[item_id]
    preparation = context_preparation(prepared)
    metadata = Attempt(
        **{name: getattr(item.body, name) for name in Attempt.model_fields}
    )
    return ContextAttemptItem(
        type="attempt",
        item_id=item.item_id,
        sequence=item.sequence,
        body=ContextAttemptBody(intent_item_ids=item.body.intent_item_ids),
        frozen_attempt=metadata,
        preparation=preparation,
    )
