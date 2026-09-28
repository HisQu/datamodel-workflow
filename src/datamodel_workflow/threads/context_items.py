"""Load the bounded audit window needed by the pure carry-forward projection."""

from __future__ import annotations

from .models import Attempt, ThreadScope
from .repository import MongoDocument, ThreadConflict, ThreadRepository


async def context_items(
    repository: ThreadRepository,
    thread: MongoDocument,
    scope: ThreadScope,
    *,
    selected_message_id: str | None = None,
) -> list[MongoDocument]:
    thread_id = thread["_id"]
    first = await repository.items.find_one(
        {
            "thread_id": thread_id,
            "item_id": f"{thread_id}:initial",
            "type": "user_message",
        }
    )
    if first is None:
        raise ThreadConflict("original intent audit is missing", thread)
    checkpoints = (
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
    checkpoint = checkpoints[0] if checkpoints else None
    items = [first, *([checkpoint] if checkpoint else [])]
    after = checkpoint["sequence"] if checkpoint else first["sequence"]
    while True:
        page = await repository.items.find({
            "thread_id": thread_id, "sequence": {"$gt": after},
            "type": {"$in": ["user_message", "attempt", "model_review", "cq_review",
                             "artifact_review"]},
        }, {"item_id": 1, "sequence": 1, "type": 1, "body.text": 1,
            "body.intent_item_ids": 1, "body.draft_item_id": 1,
            "body.draft_revision": 1, "body.decision": 1}).sort("sequence", 1).limit(1000).to_list(1000)
        items.extend(page)
        if len(items) > 100000:
            raise ThreadConflict("effective audit window exceeds 100000 small items", thread)
        if len(page) < 1000:
            break
        after = page[-1]["sequence"]
    present = {item["item_id"] for item in items}
    selected_ids = {
        message_id for item in items if item["type"] == "attempt"
        for message_id in item["body"].get("intent_item_ids", ())
    }
    if selected_message_id is not None:
        selected_ids.add(selected_message_id)
    missing = selected_ids - present
    if missing:
        messages = await repository.items.find({
            "thread_id": thread_id, "item_id": {"$in": list(missing)},
            "type": "user_message",
        }, {"item_id": 1, "sequence": 1, "type": 1, "body.text": 1}).to_list(len(missing))
        if {message["item_id"] for message in messages} != missing:
            raise ThreadConflict("selected correction audit is missing", thread)
        items.extend(messages)
    for item_id, kind in (
        (thread.get("current_attempt_id"), "attempt"),
        ((thread.get("current_draft") or {}).get("item_id"), "draft"),
    ):
        if item_id:
            projection = ({"item_id": 1, "sequence": 1, "type": 1,
                           **{f"body.{name}": 1 for name in Attempt.model_fields},
                           "body.prepared.kind": 1, "body.prepared.prompt_yaml": 1}
                          if kind == "attempt" else None)
            item = await repository.items.find_one({
                "thread_id": thread_id, "item_id": item_id, "type": kind,
            }, projection)
            if item is None:
                raise ThreadConflict("current audit item is missing", thread)
            items.append(item)
    current_draft = next((item for item in reversed(items)
                          if item["type"] == "draft" and item["item_id"] ==
                          (thread.get("current_draft") or {}).get("item_id")), None)
    if current_draft is not None:
        draft_attempt_id = current_draft["body"]["attempt_id"]
        if not any(item["type"] == "attempt" and item["item_id"] == draft_attempt_id
                   and isinstance(item.get("body", {}).get("prepared"), dict)
                   for item in items):
            attempt = await repository.items.find_one({
                "thread_id": thread_id, "item_id": draft_attempt_id, "type": "attempt",
            }, {"item_id": 1, "sequence": 1, "type": 1,
                "body.prepared.kind": 1, "body.prepared.prompt_yaml": 1})
            if attempt is None:
                raise ThreadConflict("draft's frozen attempt audit is missing", thread)
            items.append(attempt)
    return items
