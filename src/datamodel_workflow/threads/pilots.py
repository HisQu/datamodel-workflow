"""Frozen draft-pilot membership and facts from existing extraction audits."""

from __future__ import annotations

from ..errors import IntegrityViolation, InvalidRequest, ResourceNotFound, stored_data_errors

from datetime import UTC, datetime
from typing import Any, Literal, cast

from pymongo.errors import DuplicateKeyError
from pydantic import BaseModel, ConfigDict

from ..extraction.prepared import extraction_input_sha256
from ..text_references import DocumentRef
from .models import ModellingDraftRef, Status, ThreadScope
from .context_items import context_audit_item
from .repository import MongoDocument, ThreadConflict, ThreadRepository


class PilotAttemptFact(BaseModel):
    """The scoped join's small fields, without the candidate or attempt payload."""
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")
    storage_id: str
    thread_id: str
    attempt_id: str
    thread_status: Status
    current_attempt_id: str | None


class PilotReviewFact(BaseModel):
    """The decision projection has no prepared payload or release authority."""
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")
    item_id: str
    decision: Literal["reviewed", "changes_requested"]


def _pilot_review_fact(row: MongoDocument) -> PilotReviewFact:
    with stored_data_errors():
        item = context_audit_item(row)
        if item.type != "extraction_review":
            raise IntegrityViolation("pilot review projection has the wrong audit kind")
        return PilotReviewFact(item_id=item.item_id, decision=item.body["decision"])


def _pilot_attempt_fact(row: MongoDocument) -> PilotAttemptFact:
    thread = row["thread"][0]
    return PilotAttemptFact.model_validate({
        "storage_id": row["_id"], "thread_id": row["thread_id"],
        "attempt_id": row["item_id"], "thread_status": thread["status"],
        "current_attempt_id": thread.get("current_attempt_id"),
    })


class ExtractionPilots:
    def __init__(self, database: Any) -> None:
        self.repository = ThreadRepository(database)
        self.plans: Any = database["extraction_pilots"]

    async def existing(
        self, thread_id: str, scope: ThreadScope, *, pilot_id: str,
        expected_revision: int, candidate_sha256: str,
        model_draft: ModellingDraftRef | None = None,
    ) -> MongoDocument | None:
        stored = await self.plans.find_one({"_id": pilot_id})
        if stored is None:
            return None
        if any((stored.get(key) != value) for key, value in {
            "thread_id": thread_id, "project_id": scope.project_id,
            "owner_id": scope.owner_id, "expected_revision": expected_revision,
            "candidate_sha256": candidate_sha256,
            "model_draft": model_draft.model_dump(mode="json") if model_draft else None,
        }.items()):
            raise ThreadConflict("pilot ID belongs to another registration")
        return await self.get(thread_id, pilot_id, scope)

    async def register(
        self, thread_id: str, scope: ThreadScope, *, pilot_id: str,
        expected_revision: int, candidate_sha256: str,
        model_draft: ModellingDraftRef | None = None,
    ) -> MongoDocument:
        existing = await self.existing(
            thread_id, scope, pilot_id=pilot_id, expected_revision=expected_revision,
            candidate_sha256=candidate_sha256,
            model_draft=model_draft,
        )
        if existing is not None:
            return existing
        thread = await self.repository.get(thread_id, scope)
        if thread.task != "extraction" or thread.revision != expected_revision:
            raise ThreadConflict("pilot needs the observed extraction thread revision", thread)
        documents = [document.model_dump(mode="json") for document in thread.documents]
        if not documents:
            raise InvalidRequest("pilot needs linked sources", code="thread.pilot.sources_required")
        plan = {
            "_id": pilot_id, "thread_id": thread_id, "project_id": scope.project_id,
            "owner_id": scope.owner_id, "branch": thread.branch,
            "candidate_sha256": candidate_sha256, "documents": documents,
            "expected_revision": expected_revision,
            "model_draft": model_draft.model_dump(mode="json") if model_draft else None,
        }
        await self.repository.items.create_index([
            ("type", 1), ("body.prepared.kind", 1),
            ("body.prepared.candidate.candidate_sha256", 1),
            ("body.prepared.source.document.document_id", 1),
            ("created_at", -1),
        ])
        try:
            await self.plans.insert_one({**plan, "created_at": datetime.now(UTC)})
        except DuplicateKeyError:
            return cast(MongoDocument, await self.existing(
                thread_id, scope, pilot_id=pilot_id,
                expected_revision=expected_revision, candidate_sha256=candidate_sha256,
                model_draft=model_draft,
            ))
        return await self.get(thread_id, pilot_id, scope)

    async def list(
        self, thread_id: str, scope: ThreadScope, *, after: str | None = None,
        limit: int,
    ) -> MongoDocument:
        if limit < 1:
            raise InvalidRequest("pilot page limit must be positive", code="thread.pilot.page_limit")
        await self.repository.get(thread_id, scope)
        query: MongoDocument = {
            "thread_id": thread_id, "project_id": scope.project_id,
            "owner_id": scope.owner_id,
        }
        if after is not None:
            anchor = await self.plans.find_one({**query, "_id": after})
            if anchor is None:
                raise ResourceNotFound("pilot cursor not found in owner/project/thread scope")
            query["$or"] = [
                {"created_at": {"$lt": anchor["created_at"]}},
                {"created_at": anchor["created_at"], "_id": {"$lt": after}},
            ]
        rows = await self.plans.find(query, {"documents": 0}).sort(
            [("created_at", -1), ("_id", -1)]
        ).limit(limit + 1).to_list(limit + 1)
        page = rows[:limit]
        return {"items": [{"pilot_id": row["_id"], "thread_id": row["thread_id"],
                 "candidate_sha256": row["candidate_sha256"],
                 "model_draft": row.get("model_draft"),
                 "created_at": row["created_at"].replace(tzinfo=UTC).isoformat()}
                for row in page],
                "next_after": page[-1]["_id"] if len(rows) > limit else None}

    async def get(self, thread_id: str, pilot_id: str, scope: ThreadScope) -> MongoDocument:
        await self.repository.get(thread_id, scope)
        plan = await self.plans.find_one({
            "_id": pilot_id, "thread_id": thread_id,
            "project_id": scope.project_id, "owner_id": scope.owner_id,
        })
        if plan is None:
            raise ResourceNotFound("pilot not found in owner/project/thread scope")
        with stored_data_errors():
            members = [await self._member(plan, DocumentRef.model_validate(value))
                       for value in plan["documents"]]
        counts: dict[str, int] = {}
        for member in members:
            status = str(member["status"])
            counts[status] = counts.get(status, 0) + 1
        return {
            "pilot_id": pilot_id, "thread_id": thread_id,
            "candidate_sha256": plan["candidate_sha256"],
            "model_draft": plan.get("model_draft"),
            "created_at": plan["created_at"].replace(tzinfo=UTC).isoformat(),
            "authority": "draft",
            "release_authorized": False, "total": len(members), "counts": counts,
            "unassessed_cq_count": sum(len(member.get("unassessed_cqs", [])) for member in members),
            "members": members,
        }

    async def _member(self, plan: MongoDocument, document: DocumentRef) -> MongoDocument:
        source = document.model_dump(mode="json")
        cursor = await self.repository.items.aggregate([{
            "$match": {
            "type": "attempt",
            "body.prepared.kind": "extraction",
            "body.prepared.candidate.candidate_sha256": plan["candidate_sha256"],
            "body.prepared.source.document": source,
            },
        }, {"$lookup": {
            "from": "threads", "localField": "thread_id", "foreignField": "_id",
            "pipeline": [{"$match": {
                "project_id": plan["project_id"], "owner_id": plan["owner_id"],
                "branch": plan["branch"], "task": "extraction",
            }}, {"$project": {"status": 1, "current_attempt_id": 1}}],
            "as": "thread",
        }}, {"$match": {"thread.0": {"$exists": True}}},
        {"$project": {"thread_id": 1, "item_id": 1, "sequence": 1,
                      "created_at": 1, "thread": 1}},
        {"$sort": {"created_at": -1, "thread_id": -1, "sequence": -1, "_id": -1}},
        {"$limit": 1},
        ])
        attempts = await cursor.to_list(1)
        if not attempts:
            return {"source": source, "status": "missing"}
        attempt = _pilot_attempt_fact(attempts[0])
        frozen = await self.repository.items.find_one(
            {"_id": attempt.storage_id, "thread_id": attempt.thread_id,
             "item_id": attempt.attempt_id, "type": "attempt"},
            projection={"body.prepared.candidate": 0},
        )
        if frozen is None:
            raise IntegrityViolation("pilot attempt disappeared during projection")
        input_sha256 = extraction_input_sha256(
            context_audit_item(frozen).body["prepared"], plan["candidate_sha256"],
        )
        fact: MongoDocument = {
            "source": source, "thread_id": attempt.thread_id,
            "attempt_id": attempt.attempt_id,
        }
        draft = await self.repository.items.find_one({
            "thread_id": attempt.thread_id, "type": "draft",
            "body.attempt_id": attempt.attempt_id,
        }, projection={"item_id": 1, "sequence": 1, "type": 1, "body.revision": 1,
                       "body.content.kind": 1, "body.content.candidate_sha256": 1,
                       "body.content.run_input_sha256": 1,
                       "body.content.report.valid": 1,
                       "body.content.unassessed_cqs": 1}, sort=[("sequence", -1)])
        if draft is None:
            fact["status"] = (attempt.thread_status if attempt.current_attempt_id == attempt.attempt_id
                              else "no_draft")
            return fact
        draft_fact = context_audit_item(draft)
        content = draft_fact.body.get("content", {})
        fact.update({
            "draft_item_id": draft_fact.item_id, "draft_revision": draft_fact.body["revision"],
            "unassessed_cqs": content.get("unassessed_cqs", []),
            "technical_valid": content.get("report", {}).get("valid") is True,
        })
        if (content.get("kind") != "extraction"
                or content.get("candidate_sha256") != plan["candidate_sha256"]
                or content.get("run_input_sha256") != input_sha256):
            fact["status"] = "identity_mismatch"
            return fact
        review = await self.repository.items.find_one({
            "thread_id": attempt.thread_id, "type": "extraction_review",
            "body.draft_item_id": draft_fact.item_id,
            "body.draft_revision": draft_fact.body["revision"],
            "body.candidate_sha256": content["candidate_sha256"],
            "body.run_input_sha256": content.get("run_input_sha256"),
            "body.authority": "draft", "body.release_authorized": False,
        }, projection={"item_id": 1, "sequence": 1, "type": 1, "body.decision": 1})
        if review is None:
            fact["status"] = "technical_failed" if not fact["technical_valid"] else "needs_review"
        else:
            review_fact = _pilot_review_fact(review)
            fact["review_item_id"] = review_fact.item_id
            fact["status"] = review_fact.decision
        return fact
