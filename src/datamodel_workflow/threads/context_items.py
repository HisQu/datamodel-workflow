"""Load the bounded audit window needed by the pure carry-forward projection."""

from __future__ import annotations

from ..errors import IntegrityViolation, stored_data_errors
from typing import Any, Protocol
from pydantic import BaseModel, ConfigDict, Field
from ..text_references import ReferenceId

from .models import Attempt, ThreadScope
from .records import ItemKind, ThreadRecord
from .repository import MongoDocument, ThreadConflict, ThreadRepository


class ContextAuditFacts(Protocol):
    @property
    def item_id(self) -> str: ...
    @property
    def type(self) -> ItemKind: ...
    @property
    def sequence(self) -> int: ...
    @property
    def body(self) -> dict[str, Any]: ...


class ContextAuditItem(BaseModel):
    """The bounded context query, intentionally excluding large prepared payloads."""

    model_config = ConfigDict(frozen=True, strict=True, extra="ignore")
    item_id: ReferenceId
    type: ItemKind
    sequence: int = Field(ge=1)
    body: dict[str, Any]


def context_audit_item(value: MongoDocument) -> ContextAuditItem:
    with stored_data_errors():
        return ContextAuditItem.model_validate(value)


async def _selected_corrections(
    repository: ThreadRepository, thread_id: str, items: list[ContextAuditItem],
    selected_message_id: str | None,
) -> list[ContextAuditItem]:
    """Recover referenced instructions that predate the bounded checkpoint window."""
    present = {item.item_id for item in items}
    selected_ids = {
        message_id for item in items if item.type == "attempt"
        for message_id in item.body.get("intent_item_ids", ())
    }
    if selected_message_id is not None:
        selected_ids.add(selected_message_id)
    missing = selected_ids - present
    if not missing:
        return []
    documents: list[MongoDocument] = await repository.items.find({
        "thread_id": thread_id, "item_id": {"$in": list(missing)},
        "type": "user_message",
    }, {"item_id": 1, "sequence": 1, "type": 1, "body.text": 1}).to_list(len(missing))
    messages = [context_audit_item(document) for document in documents]
    if {message.item_id for message in messages} != missing:
        raise IntegrityViolation('selected correction audit is missing')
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
        raise IntegrityViolation('original intent audit is missing')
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
    checkpoint = context_audit_item(checkpoint_documents[0]) if checkpoint_documents else None
    items = [first, *([checkpoint] if checkpoint else [])]
    after = checkpoint.sequence if checkpoint else first.sequence
    while True:
        page_documents: list[MongoDocument] = await repository.items.find({
            "thread_id": thread_id, "sequence": {"$gt": after},
            "type": {"$in": ["user_message", "attempt", "model_review", "cq_review",
                             "artifact_review"]},
        }, {"item_id": 1, "sequence": 1, "type": 1, "body.text": 1,
            "body.intent_item_ids": 1, "body.draft_item_id": 1,
            "body.draft_revision": 1, "body.decision": 1}).sort("sequence", 1).limit(1000).to_list(1000)
        page = [context_audit_item(document) for document in page_documents]
        items.extend(page)
        if len(items) > 100000:
            raise ThreadConflict("effective audit window exceeds 100000 small items", thread)
        if len(page) < 1000:
            break
        after = page[-1].sequence
    items.extend(await _selected_corrections(repository, thread_id, items, selected_message_id))
    for item_id, kind in (
        (thread.current_attempt_id, "attempt"),
        ((thread.current_draft.item_id if thread.current_draft else None), "draft"),
    ):
        if item_id:
            projection = ({"item_id": 1, "sequence": 1, "type": 1,
                           **{f"body.{name}": 1 for name in Attempt.model_fields},
                           "body.prepared.kind": 1, "body.prepared.prompt_yaml": 1}
                          if kind == "attempt" else None)
            document = await repository.items.find_one({
                "thread_id": thread_id, "item_id": item_id, "type": kind,
            }, projection)
            if document is None:
                raise IntegrityViolation('current audit item is missing')
            items.append(context_audit_item(document))
    current_draft = next((item for item in reversed(items)
                          if item.type == "draft" and item.item_id ==
                          (thread.current_draft.item_id if thread.current_draft else None)), None)
    if current_draft is not None:
        draft_attempt_id = current_draft.body["attempt_id"]
        if not any(item.type == "attempt" and item.item_id == draft_attempt_id
                   and isinstance(item.body.get("prepared"), dict)
                   for item in items):
            attempt_document = await repository.items.find_one({
                "thread_id": thread_id, "item_id": draft_attempt_id, "type": "attempt",
            }, {"item_id": 1, "sequence": 1, "type": 1,
                "body.prepared.kind": 1, "body.prepared.prompt_yaml": 1})
            if attempt_document is None:
                raise IntegrityViolation("draft's frozen attempt audit is missing")
            items.append(context_audit_item(attempt_document))
    return items
