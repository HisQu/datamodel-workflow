"""Scoped thread documents and replayable append-only items on standalone Mongo."""

from __future__ import annotations

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    stored_data_errors,
)

import re
from copy import deepcopy
from datetime import UTC, datetime
from dataclasses import dataclass
from typing import Any, Literal
from uuid import uuid4

from bson import BSON
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from datamodel_workflow.core.text_references import DocumentRef
from ..datamodel_snapshots.content_cache import (
    AsyncSnapshotBlobs,
    MONGO_DOCUMENT_BUDGET,
)
from ..connections.receipts import SubmissionReceipt
from ..connections.receipts import load_submission_receipts
from datamodel_workflow.threads.models import (
    Attempt,
    Draft,
    ModellingDraftRef,
    Status,
    ThreadCreate,
    transition_status,
)
from datamodel_workflow.core.scopes import ThreadScope

from .records import (
    DraftItem,
    ExtractionReviewItem,
    StageCheckpointItem,
    ThreadItemRecord,
    ThreadRecord,
    stored_item,
    stored_thread,
)
from .context_models import CarryContext
from .preparation_storage import (
    PreparationStorage,
    StoredPreparedWork,
    StoredAnnotationPreparation,
    StoredModellingPreparation,
    StoredExtractionPreparation,
)
from .prepared import PreparedWork, make_attempt
from .item_storage import ItemStorage
from .discovery import (
    HISTORY_QUERY_TIMEOUT_MS,
    RECORDED_RECIPE_PATHS,
    HistoryPage,
    HistoryFilters,
    RecipeIdentity,
    created_at_filter,
    history_search,
    older_than,
    recorded_recipe_stages,
)

MongoDocument = dict[str, Any]


def check_document_budget(document: MongoDocument, *, label: str = "workflow") -> None:
    if len(BSON.encode(document)) > MONGO_DOCUMENT_BUDGET:
        raise InvalidRequest(
            f"{label} exceeds the MongoDB document storage budget",
            code="thread.storage.document_limit",
        )


class ThreadConflict(RuntimeError):
    def __init__(self, reason: str, current: ThreadRecord | None = None) -> None:
        super().__init__(reason)
        self.current = current


class ThreadRevisionConflict(ThreadConflict):
    """The expected revision lost an optimistic write race."""


@dataclass(frozen=True)
class AuditItem:
    """Immutable audit identity and body reserved with a thread state transition."""

    item_id: str
    kind: str
    body: MongoDocument


@dataclass(frozen=True)
class ThreadIntentIdentity:
    """Original create intent checked before resolving mutable source references."""

    task: str
    branch: str
    document_ids: tuple[str, ...]
    initial_message: str
    lane: str = "interactive"
    model_draft: ModellingDraftRef | None = None


@dataclass(frozen=True)
class DraftCompletion:
    """One worker claim and its terminal technical outcome."""

    token: str
    status: Literal["needs_review", "needs_input"] = "needs_review"


class ThreadRepository:
    def __init__(
        self, database: Any, *, preparation_storage: PreparationStorage | None = None
    ) -> None:
        self.threads: Any = database["threads"]
        self.items: Any = database["thread_items"]
        self.snapshot_blobs = AsyncSnapshotBlobs(database)
        self.preparations = preparation_storage or PreparationStorage(
            self.snapshot_blobs
        )
        self.storage = ItemStorage(self.preparations)

    async def decode_item(self, document: MongoDocument) -> ThreadItemRecord:
        return await self.storage.item(document)

    async def decode_thread(self, document: MongoDocument) -> ThreadRecord:
        return await self.storage.thread(document)

    async def store_prepared(self, prepared: PreparedWork) -> StoredPreparedWork:
        """Finish immutable byte writes before a thread's audit reservation is visible."""
        return await self.preparations.store(prepared)

    async def prepared_for(
        self, thread: ThreadRecord, attempt_id: str | None = None
    ) -> PreparedWork:
        """Resolve one exact attempt through its authorized thread, including reservations."""
        selected_id = attempt_id or thread.require_attempt_id()
        current = await self.get(thread.thread_id, thread)
        pending = current.pending_item
        item = (
            pending
            if pending is not None and pending.item_id == selected_id
            else await self.item_for(current, selected_id)
        )
        if item is None or item.type != "attempt" or item.body.prepared is None:
            raise IntegrityViolation("Frozen attempt preparation is missing")
        preparation = item.body.prepared
        if (
            current.task != preparation.kind
            or item.body.kind != preparation.kind
            or item.body.input_sha256 != preparation.input_sha256
        ):
            raise IntegrityViolation(
                "Attempt preparation metadata disagrees with its recorded identity"
            )
        prepared = await self.preparations.load(preparation)
        expected = make_attempt(prepared, item.body.intent_item_ids).model_dump(
            mode="json", exclude={"attempt_id"}
        )
        recorded = item.body.model_dump(
            mode="json", include=set(Attempt.model_fields) - {"attempt_id"}
        )
        if recorded != expected:
            raise IntegrityViolation(
                "Attempt facts disagree with its frozen preparation"
            )
        return prepared

    async def submission_receipts(
        self,
        thread_id: str,
        scope: ThreadScope,
        attempt_id: str,
    ) -> tuple[SubmissionReceipt, ...]:
        """Verify owner and attempt before reading its private response facts."""
        thread = await self.get(thread_id, scope)
        attempt = await self.item_for(thread, attempt_id)
        if attempt is None or attempt.type != "attempt":
            raise ResourceNotFound("recorded attempt not found")
        return await load_submission_receipts(
            self.threads.database,
            scope.owner_id,
            scope.project_id,
            thread_id,
            attempt_id,
        )

    async def ensure_indexes(self) -> None:
        await self.snapshot_blobs.ensure_indexes()
        await self.threads.create_index(
            [("owner_id", 1), ("project_id", 1), ("status", 1), ("updated_at", -1)]
        )
        await self.threads.create_index(
            [("owner_id", 1), ("project_id", 1), ("updated_at", -1), ("_id", -1)]
        )
        await self.threads.create_index(
            [
                ("owner_id", 1),
                ("project_id", 1),
                ("branch", 1),
                ("updated_at", -1),
                ("_id", -1),
            ]
        )
        await self.threads.create_index(
            [("project_id", 1), ("documents.document_id", 1)]
        )
        await self.threads.create_index(
            [
                ("owner_id", 1),
                ("project_id", 1),
                ("branch", 1),
                ("documents.corpus_id", 1),
                ("documents.document_id", 1),
                ("updated_at", -1),
                ("_id", -1),
            ]
        )
        await self.items.create_index([("thread_id", 1), ("sequence", 1)], unique=True)
        await self.items.create_index([("thread_id", 1), ("item_id", 1)], unique=True)
        await self.items.create_index(
            [
                ("thread_id", 1),
                ("type", 1),
                ("sequence", -1),
            ]
        )
        for source_path in RECORDED_RECIPE_PATHS:
            await self.items.create_index(
                [
                    ("thread_id", 1),
                    ("type", 1),
                    *(
                        (f"body.prepared.{source_path}.{field}", 1)
                        for field in ("repository", "commit_sha", "path")
                    ),
                ]
            )

    @staticmethod
    def _item_key(thread_id: str, item_id: str) -> str:
        return f"{len(thread_id)}:{thread_id}:{item_id}"

    @classmethod
    def item_document(
        cls,
        thread_id: str,
        item_id: str,
        sequence: int,
        kind: str,
        body: MongoDocument,
        at: datetime,
    ) -> MongoDocument:
        if not isinstance(at, datetime):
            raise IntegrityViolation(
                "new audit item requires its recorded creation time"
            )
        document = {
            "_id": cls._item_key(thread_id, item_id),
            "item_id": item_id,
            "thread_id": thread_id,
            "sequence": sequence,
            "type": kind,
            "body": body,
            "created_at": at,
        }
        stored_item(document)
        return document

    @classmethod
    def initial_documents(
        cls, request: ThreadCreate, at: datetime
    ) -> tuple[MongoDocument, MongoDocument]:
        first = cls.item_document(
            request.thread_id,
            f"{request.thread_id}:initial",
            1,
            "user_message",
            {"text": request.initial_message},
            at,
        )
        thread = {
            "_id": request.thread_id,
            "project_id": request.project_id,
            "owner_id": request.owner_id,
            "task": request.task,
            "branch": request.branch,
            "documents": [doc.model_dump(mode="json") for doc in request.documents],
            "initial_document_ids": [doc.document_id for doc in request.documents],
            "intent_preview": request.initial_message.strip().splitlines()[0][:160],
            "status": request.initial_status,
            "lane": request.lane,
            "revision": 1,
            "next_sequence": 2,
            "pending_item": first,
            "current_draft": None,
            "pending_stage_review": None,
            "accept_operation_id": None,
            "current_attempt_id": None,
            "created_at": at,
            "updated_at": at,
        }
        if request.model_draft is not None:
            thread["model_draft"] = request.model_draft.model_dump(mode="json")
        stored_thread(thread)
        return thread, first

    @staticmethod
    def attempt_state(
        attempt: Attempt,
        work: MongoDocument | None,
        prepared: StoredPreparedWork | None = None,
    ) -> tuple[MongoDocument, MongoDocument]:
        changes: MongoDocument = {
            "current_attempt_id": attempt.attempt_id,
            "current_draft": None,
            "pending_stage_review": None,
        }
        body = attempt.model_dump(mode="json")
        if work is not None:
            if prepared is None:
                value = work.get("prepared")
                if isinstance(
                    value,
                    (
                        StoredAnnotationPreparation,
                        StoredModellingPreparation,
                        StoredExtractionPreparation,
                    ),
                ):
                    prepared = value
            if prepared is None:
                raise IntegrityViolation(
                    "Attempt reservation has no stored preparation"
                )
            changes.update(
                {
                    "work": {
                        **{
                            key: deepcopy(value)
                            for key, value in work.items()
                            if key != "prepared"
                        },
                        "attempt_item_id": attempt.attempt_id,
                    },
                    "status": "queued",
                }
            )
            body.update(
                prepared=prepared.model_dump(mode="json"),
                kind=prepared.kind,
                input_sha256=prepared.input_sha256,
            )
            if prepared.kind == "extraction":
                body.update(
                    candidate_sha256=prepared.candidate.candidate_sha256,
                    source_document=prepared.source.document.model_dump(mode="json"),
                )
            else:
                body["prompt_sha256"] = prepared.prompt_sha256
        return body, changes

    @staticmethod
    def _scope(thread_id: str, scope: ThreadScope) -> MongoDocument:
        return {
            "_id": thread_id,
            "project_id": scope.project_id,
            "owner_id": scope.owner_id,
        }

    async def get(self, thread_id: str, scope: ThreadScope) -> ThreadRecord:
        thread = await self.threads.find_one(self._scope(thread_id, scope))
        if thread is None:
            raise ResourceNotFound("thread not found in owner/project scope")
        return await self.decode_thread(thread)

    async def item_for(
        self, thread: ThreadRecord, item_id: str
    ) -> ThreadItemRecord | None:
        """Read one exact audit item after its thread was resolved in caller scope."""
        row = await self.items.find_one(
            {"thread_id": thread.thread_id, "item_id": item_id}
        )
        return await self.decode_item(row) if row is not None else None

    async def checkpoint_items(
        self,
        thread: ThreadRecord,
        attempt_id: str,
        *,
        through_ordinal: int | None = None,
    ) -> list[StageCheckpointItem]:
        """Read the recorded prefix of one authorized thread attempt."""
        query: MongoDocument = {
            "thread_id": thread.thread_id,
            "type": "stage_checkpoint",
            "body.run_id": attempt_id,
        }
        if through_ordinal is not None:
            query["body.ordinal"] = {"$lte": through_ordinal}
        rows = await self.items.find(query).sort("sequence", 1).to_list(length=None)
        records: list[StageCheckpointItem] = []
        for row in rows:
            record = await self.decode_item(row)
            if record.type != "stage_checkpoint":
                raise IntegrityViolation("Checkpoint query returned another item kind")
            records.append(record)
        return records

    async def saved_artifact_items(
        self,
        thread: ThreadRecord,
        *,
        after_sequence: int,
        limit: int,
    ) -> list[DraftItem | StageCheckpointItem]:
        """Read a saved-artifact page, including its existing lookahead row."""
        rows = (
            await self.items.find(
                {
                    "thread_id": thread.thread_id,
                    "type": {"$in": ["draft", "stage_checkpoint"]},
                    "sequence": {"$gt": after_sequence},
                }
            )
            .sort("sequence", 1)
            .limit(limit + 1)
            .to_list(length=limit + 1)
        )
        records: list[DraftItem | StageCheckpointItem] = []
        for row in rows:
            record = await self.decode_item(row)
            if record.type not in {"draft", "stage_checkpoint"}:
                raise IntegrityViolation("Artifact query returned another item kind")
            if record.type == "draft" or record.type == "stage_checkpoint":
                records.append(record)
        return records

    async def extraction_review_item(
        self,
        thread: ThreadRecord,
        draft_item_id: str,
    ) -> ExtractionReviewItem | None:
        """Read the existing extraction decision for this authorized saved draft."""
        row = await self.items.find_one(
            {
                "thread_id": thread.thread_id,
                "type": "extraction_review",
                "body.draft_item_id": draft_item_id,
            }
        )
        if row is None:
            return None
        record = stored_item(row)
        if record.type != "extraction_review":
            raise IntegrityViolation(
                "Extraction review query returned another item kind"
            )
        return record

    async def review_decision_item(
        self,
        thread: ThreadRecord,
        draft_item_id: str,
        kind: Literal["model_review", "cq_review", "artifact_review"],
    ) -> ThreadItemRecord | None:
        """Read any existing decision for the exact draft and owning review family."""
        row = await self.items.find_one(
            {
                "thread_id": thread.thread_id,
                "type": kind,
                "body.draft_item_id": draft_item_id,
            }
        )
        return stored_item(row) if row is not None else None

    async def find_existing_intent(
        self,
        thread_id: str,
        scope: ThreadScope,
        identity: ThreadIntentIdentity,
    ) -> ThreadRecord | None:
        """Match immutable create identity even after links or source bytes change."""
        existing = await self.threads.find_one(self._scope(thread_id, scope))
        if existing is None:
            return None
        existing = await self.decode_thread(existing)
        original_ids = existing.initial_document_ids or tuple(
            doc.document_id for doc in existing.documents
        )
        if (
            existing.task != identity.task
            or existing.branch != identity.branch
            or existing.lane != identity.lane
            or original_ids != identity.document_ids
            or existing.model_draft != identity.model_draft
        ):
            raise ThreadConflict(
                "thread ID reused with different creation data", existing
            )
        initial_id = f"{thread_id}:initial"
        pending = existing.pending_item
        first = pending if pending and pending.item_id == initial_id else None
        raw_first = (
            await self.items.find_one(
                {
                    "thread_id": thread_id,
                    "item_id": initial_id,
                }
            )
            if first is None
            else None
        )
        if raw_first is not None:
            first = stored_item(raw_first)
        if (
            first is None
            or first.type != "user_message"
            or first.body.text != identity.initial_message
        ):
            raise ThreadConflict(
                "thread ID reused with different initial message", existing
            )
        await self.recover_item(thread_id, scope)
        return await self.get(thread_id, scope)

    async def create(
        self,
        request: ThreadCreate,
        *,
        continuation: tuple[str, int, CarryContext] | None = None,
    ) -> ThreadRecord:
        if continuation is not None:
            source_id, source_revision, context = continuation
            source = await self.get(source_id, request)
            if (
                request.task != "datamodel"
                or request.initial_status != "queued"
                or source.revision != source_revision
                or source.branch != request.branch
                or not (
                    source.task == request.task == "datamodel"
                    or (
                        source.task == "extraction"
                        and context.extraction_exception is not None
                    )
                )
                or context.project_id != request.project_id
                or context.owner_id != request.owner_id
                or context.branch != request.branch
            ):
                raise ThreadConflict(
                    "continuation source changed or differs in scope", source
                )
        thread, _first = self.initial_documents(request, datetime.now(UTC))
        if continuation is not None:
            thread["continuation_source"] = {
                "thread_id": source_id,
                "revision": source_revision,
            }
            thread["continuation_pending"] = context.model_dump(
                mode="json", exclude_unset=True
            )
            check_document_budget(thread, label="continuation")
        try:
            await self.threads.insert_one(thread)
        except DuplicateKeyError:
            existing = await self.get(request.thread_id, request)
            if existing.continuation_source != stored_thread(
                thread
            ).continuation_source or (
                continuation is not None
                and existing.continuation_pending
                not in (None, stored_thread(thread).continuation_pending)
            ):
                raise ThreadConflict(
                    "thread ID reused with different continuation", existing
                ) from None
            matched = await self.find_existing_intent(
                request.thread_id,
                request,
                ThreadIntentIdentity(
                    task=request.task,
                    branch=request.branch,
                    document_ids=tuple(doc.document_id for doc in request.documents),
                    initial_message=request.initial_message,
                    lane=request.lane,
                    model_draft=request.model_draft,
                ),
            )
            if matched is None:
                raise ResourceNotFound(
                    "thread not found in owner/project scope"
                ) from None
        await self.recover_item(request.thread_id, request)
        return await self.get(request.thread_id, request)

    async def list_for(
        self,
        scope: ThreadScope,
        *,
        corpus_id: str,
        page: HistoryPage = HistoryPage(),
        filters: HistoryFilters = HistoryFilters(),
        recipe: RecipeIdentity = RecipeIdentity(),
    ) -> list[ThreadRecord]:
        """Search scoped threads without loading transcripts into application memory."""
        after, limit = page.after, page.limit
        branch, task, document_id, status = (
            filters.branch,
            filters.task,
            filters.document_id,
            filters.status,
        )
        q, selected_corpus_id = filters.q, filters.corpus_id
        created_after, created_before = filters.created_after, filters.created_before
        needle = history_search(q, limit)
        query: MongoDocument = {
            "project_id": scope.project_id,
            "owner_id": scope.owner_id,
        }
        query.update(created_at_filter(created_after, created_before))
        if branch is not None:
            query["branch"] = branch
        if task is not None:
            query["task"] = task
        if document_id is not None or selected_corpus_id is not None:
            query["documents"] = {
                "$elemMatch": {
                    "project_id": scope.project_id,
                    "corpus_id": selected_corpus_id or corpus_id,
                    **({"document_id": document_id} if document_id is not None else {}),
                }
            }
        if status is not None:
            query["status"] = status
        recipe_stages = recorded_recipe_stages(
            recipe.repository, recipe.commit_sha, recipe.path
        )

        def search_stages() -> list[MongoDocument]:
            if not needle:
                return []
            literal = re.escape(needle)
            return [
                {
                    "$lookup": {
                        "from": "thread_items",
                        "let": {"thread_id": "$_id"},
                        "pipeline": [
                            {
                                "$match": {
                                    "$expr": {"$eq": ["$thread_id", "$$thread_id"]},
                                    "$or": [
                                        {
                                            "type": "user_message",
                                            "body.text": {
                                                "$regex": literal,
                                                "$options": "i",
                                            },
                                        },
                                        {
                                            "type": "draft",
                                            "body.assistant_texts": {
                                                "$regex": literal,
                                                "$options": "i",
                                            },
                                        },
                                    ],
                                }
                            },
                            {"$limit": 1},
                            {"$project": {"_id": 1}},
                        ],
                        "as": "matching_message",
                    }
                },
                {
                    "$match": {
                        "$or": [
                            {"_id": {"$regex": literal, "$options": "i"}},
                            {
                                "documents.document_id": {
                                    "$regex": literal,
                                    "$options": "i",
                                }
                            },
                            {"matching_message.0": {"$exists": True}},
                            {
                                "pending_item.type": "user_message",
                                "pending_item.body.text": {
                                    "$regex": literal,
                                    "$options": "i",
                                },
                            },
                        ]
                    }
                },
                {"$unset": "matching_message"},
            ]

        if after:
            cursor_query = await self.threads.aggregate(
                [
                    {"$match": {**query, "_id": after}},
                    *recipe_stages,
                    *search_stages(),
                    {"$project": {"updated_at": 1}},
                ],
                maxTimeMS=HISTORY_QUERY_TIMEOUT_MS,
            )
            cursor = await cursor_query.to_list(1)
            if not cursor:
                raise ResourceNotFound("thread cursor not found in this listing scope")
            query.update(older_than("updated_at", cursor[0]["updated_at"], after))
        pipeline: list[MongoDocument] = [
            {"$match": query},
            {"$sort": {"updated_at": -1, "_id": -1}},
            *recipe_stages,
            *search_stages(),
            {"$limit": limit},
            {
                "$lookup": {
                    "from": "thread_items",
                    "let": {"thread_id": "$_id"},
                    "pipeline": [
                        {
                            "$match": {
                                "$expr": {"$eq": ["$thread_id", "$$thread_id"]},
                                "type": "user_message",
                            }
                        },
                        {"$sort": {"sequence": -1}},
                        {"$limit": 1},
                    ],
                    "as": "latest_message",
                }
            },
        ]
        listing = await self.threads.aggregate(
            pipeline, maxTimeMS=HISTORY_QUERY_TIMEOUT_MS
        )
        rows = await listing.to_list(limit)
        records = []
        for row in rows:
            latest = row.pop("latest_message", [])
            record = await self.decode_thread(row)
            message = stored_item(latest[0]) if latest else None
            pending = record.pending_item
            if (
                pending
                and pending.type == "user_message"
                and (message is None or pending.sequence > message.sequence)
            ):
                message = pending
            preview = (
                message.body.text.strip().replace("\n", " ")[:160]
                if message is not None and message.type == "user_message"
                else ""
            )
            records.append(record.model_copy(update={"message_preview": preview}))
        return records

    async def recover_item(self, thread_id: str, scope: ThreadScope) -> None:
        """Finish a reserved item. The reservation and thread state share one atomic write."""
        thread = await self.get(thread_id, scope)
        item = thread.pending_item
        if item is None:
            return
        item_document = self.storage.publication(item)
        try:
            await self.items.insert_one(item_document)
        except DuplicateKeyError:
            existing = await self.items.find_one({"_id": item.storage_id})
            if existing is None or {
                key: value for key, value in existing.items() if key != "created_at"
            } != {
                key: value
                for key, value in item_document.items()
                if key != "created_at"
            }:
                raise IntegrityViolation("audit item identity collision") from None
        await self.threads.update_one(
            {**self._scope(thread_id, scope), "pending_item._id": item.storage_id},
            {"$set": {"pending_item": None}},
        )

    async def record_item(
        self,
        thread_id: str,
        scope: ThreadScope,
        *,
        item: AuditItem,
        expected_revision: int,
        changes: MongoDocument | None = None,
        required: MongoDocument | None = None,
    ) -> ThreadItemRecord:
        item_id, kind, body = item.item_id, item.kind, item.body
        query = {
            **self._scope(thread_id, scope),
            "revision": expected_revision,
            "pending_item": None,
            **(required or {}),
        }
        thread = await self.get(thread_id, scope)
        if thread.pending_item:
            await self.recover_item(thread_id, scope)
            thread = await self.get(thread_id, scope)
        if thread.revision != expected_revision:
            raise ThreadRevisionConflict("stale thread revision", thread)
        if await self.items.find_one({"thread_id": thread_id, "item_id": item_id}):
            raise ThreadConflict("item ID already exists in this thread", thread)
        sequence = thread.next_sequence
        reservation = await self.storage.freeze(
            stored_item(
                self.item_document(
                    thread_id, item_id, sequence, kind, body, datetime.now(UTC)
                )
            )
        )
        if kind == "draft":
            reservation["body"].pop("assistant_texts", None)
        update = {
            "$set": {
                "pending_item": reservation,
                "updated_at": reservation["created_at"],
                **(changes or {}),
            },
            "$inc": {"revision": 1, "next_sequence": 1},
        }
        projected = thread.storage_document()
        for key, value in update["$set"].items():
            target = projected
            parts = key.split(".")
            for part in parts[:-1]:
                child = target.get(part)
                if not isinstance(child, dict):
                    raise IntegrityViolation(
                        "stored update path has no parent envelope"
                    )
                target = child
            target[parts[-1]] = value
        projected["revision"] += 1
        projected["next_sequence"] += 1
        await self.decode_thread(projected)
        check_document_budget(projected)
        result = await self.threads.find_one_and_update(
            query, update, return_document=ReturnDocument.AFTER
        )
        if result is None:
            raise ThreadRevisionConflict(
                "thread changed during item reservation",
                await self.get(thread_id, scope),
            )
        await self.recover_item(thread_id, scope)
        return await self.decode_item(reservation)

    async def add_message(
        self,
        thread_id: str,
        scope: ThreadScope,
        text: str,
        expected_revision: int,
        *,
        item_id: str | None = None,
        notes_only: bool = False,
    ) -> ThreadItemRecord:
        if not text.strip():
            raise InvalidRequest(
                "message must contain text", code="thread.message.text_required"
            )
        await self.get(thread_id, scope)
        message_id = item_id or str(uuid4())
        existing = await self.items.find_one(
            {"thread_id": thread_id, "item_id": message_id}
        )
        if existing is not None:
            if existing["type"] == "user_message" and existing["body"] == {
                "text": text
            }:
                return stored_item(existing)
            raise ThreadConflict(
                "message ID reused with different content",
                await self.get(thread_id, scope),
            )
        try:
            return await self.record_item(
                thread_id,
                scope,
                item=AuditItem(
                    item_id=message_id, kind="user_message", body={"text": text}
                ),
                expected_revision=expected_revision,
                required={
                    "accept_operation_id": None,
                    "status": {"$in": ["needs_input", "needs_review", "failed"]}
                    if notes_only
                    else {"$nin": ["accepted", "discarded", "cancelled"]},
                },
            )
        except ThreadConflict:
            existing = await self.items.find_one(
                {"thread_id": thread_id, "item_id": message_id}
            )
            if (
                existing is not None
                and existing["type"] == "user_message"
                and existing["body"] == {"text": text}
            ):
                return stored_item(existing)
            raise

    async def replace_documents(
        self,
        thread_id: str,
        scope: ThreadScope,
        documents: tuple[DocumentRef, ...],
        expected_revision: int,
    ) -> ThreadRecord:
        thread = await self.get(thread_id, scope)
        if (not documents and thread.task != "datamodel") or len(documents) > 20:
            raise InvalidRequest(
                "thread requires an allowed number of linked documents",
                code="thread.documents.count",
            )
        if any(doc.project_id != scope.project_id for doc in documents):
            raise InvalidRequest(
                "linked document belongs to another project",
                code="thread.documents.project_mismatch",
            )
        if len({doc.document_id for doc in documents}) != len(documents):
            raise InvalidRequest(
                "duplicate linked document ID", code="thread.documents.id_duplicate"
            )
        serialized = [doc.model_dump(mode="json") for doc in documents]
        if thread.current_draft and thread.work:
            targets = await self._attempt_documents(thread, scope)
            if any(doc not in documents for doc in targets):
                resolved_modelling = (
                    thread.task == "datamodel"
                    and thread.status == "needs_input"
                    and await self.items.find_one(
                        {
                            "thread_id": thread_id,
                            "type": {
                                "$in": ["model_review", "cq_review", "artifact_review"]
                            },
                            "body.draft_item_id": thread.current_draft.item_id,
                            "body.draft_revision": thread.current_draft.revision,
                        }
                    )
                    is not None
                )
                if not resolved_modelling:
                    raise ThreadConflict(
                        "resolve the current draft before changing its source references",
                        thread,
                    )
        await self.record_item(
            thread_id,
            scope,
            item=AuditItem(
                item_id=str(uuid4()), kind="documents", body={"documents": serialized}
            ),
            expected_revision=expected_revision,
            changes={"documents": serialized},
            required={
                "status": {"$in": ["needs_input", "needs_review", "failed"]},
                "accept_operation_id": None,
            },
        )
        return await self.get(thread_id, scope)

    async def _attempt_documents(
        self,
        thread: ThreadRecord,
        scope: ThreadScope,
    ) -> tuple[DocumentRef, ...]:
        """The attempt audit owns pinned references; storage need not load the engine."""
        await self.recover_item(thread.thread_id, scope)
        attempt = await self.items.find_one(
            {
                "thread_id": thread.thread_id,
                "item_id": thread.current_attempt_id,
                "type": "attempt",
            }
        )
        if attempt is None:
            raise IntegrityViolation("frozen attempt audit is missing")
        with stored_data_errors():
            return tuple(
                DocumentRef.model_validate(document)
                for document in attempt["body"]["documents"]
            )

    async def add_attempt(
        self,
        thread_id: str,
        scope: ThreadScope,
        attempt: Attempt,
        expected_revision: int,
        *,
        work: MongoDocument | None = None,
    ) -> ThreadItemRecord:
        thread = await self.get(thread_id, scope)
        linked = thread.documents
        pinned_targets = (
            await self._attempt_documents(thread, scope) if thread.work else []
        )
        if any(
            doc not in linked and doc not in pinned_targets for doc in attempt.documents
        ):
            raise InvalidRequest(
                "attempt references a document outside the thread",
                code="thread.attempt.document_not_linked",
            )
        for item_id in attempt.intent_item_ids:
            item = await self.items.find_one(
                {"item_id": item_id, "thread_id": thread_id, "type": "user_message"}
            )
            if item is None:
                raise InvalidRequest(
                    "attempt intent must reference an existing user message",
                    code="thread.intent.message_invalid",
                )
        preparation = None
        if work is not None:
            value = work.get("prepared")
            if value is not None:
                preparation = (
                    value
                    if isinstance(
                        value,
                        (
                            StoredAnnotationPreparation,
                            StoredModellingPreparation,
                            StoredExtractionPreparation,
                        ),
                    )
                    else await self.store_prepared(value)
                )
        body, changes = self.attempt_state(attempt, work, preparation)
        required: MongoDocument = {
            "accept_operation_id": None,
            "pending_stage_review": None,
            "status": {"$nin": ["accepted", "discarded", "cancelled", "running"]},
        }
        return await self.record_item(
            thread_id,
            scope,
            item=AuditItem(item_id=attempt.attempt_id, kind="attempt", body=body),
            expected_revision=expected_revision,
            changes=changes,
            required=required,
        )

    async def add_draft(
        self,
        thread_id: str,
        scope: ThreadScope,
        draft: Draft,
        expected_revision: int,
        *,
        item_id: str | None = None,
        completion: DraftCompletion | None = None,
        review_status: Literal["needs_review", "needs_input"] | None = None,
    ) -> ThreadItemRecord:
        attempt = await self.items.find_one(
            {"item_id": draft.attempt_id, "thread_id": thread_id, "type": "attempt"}
        )
        if attempt is None:
            raise IntegrityViolation("draft references an unknown attempt")
        thread = await self.get(thread_id, scope)
        if thread.current_attempt_id != draft.attempt_id:
            raise IntegrityViolation("draft must belong to the current attempt")
        previous = thread.current_draft
        if previous and draft.revision != previous.revision + 1:
            raise IntegrityViolation("draft revision must advance by one")
        if not previous and draft.revision != 1:
            raise IntegrityViolation("first draft revision must be one")
        draft_item_id = item_id or str(uuid4())
        changes: MongoDocument = {
            "current_draft": {"item_id": draft_item_id, "revision": draft.revision}
        }
        required: MongoDocument = {
            "accept_operation_id": None,
            "current_attempt_id": draft.attempt_id,
            "status": {"$nin": ["accepted", "discarded", "cancelled"]},
        }
        if completion is not None:
            changes.update({"status": completion.status, "work.token": None})
            required.update({"status": "running", "work.token": completion.token})
        elif review_status is not None:
            changes.update({"status": review_status})
            required.update(
                {"status": {"$in": ["needs_review", "needs_input", "queued"]}}
            )
        return await self.record_item(
            thread_id,
            scope,
            item=AuditItem(
                item_id=draft_item_id,
                kind="draft",
                body=deepcopy(draft.model_dump(mode="json")),
            ),
            expected_revision=expected_revision,
            changes=changes,
            required=required,
        )

    async def transition(
        self,
        thread_id: str,
        scope: ThreadScope,
        target: Status,
        expected_revision: int,
        *,
        reason: str | None = None,
    ) -> ThreadItemRecord:
        thread = await self.get(thread_id, scope)
        transition_status(thread.status, target)
        if target == "cancelled" and not reason:
            raise InvalidRequest(
                "cancellation requires a reason",
                code="thread.cancellation.reason_required",
            )
        if target == "queued" and thread.pending_stage_review is not None:
            raise ThreadConflict(
                "decide the pending stage review before resuming", thread
            )
        changes: MongoDocument = {"status": target}
        if target in {"cancelled", "discarded"}:
            changes["pending_stage_review"] = None
        return await self.record_item(
            thread_id,
            scope,
            item=AuditItem(
                item_id=str(uuid4()),
                kind="status",
                body={"from": thread.status, "to": target, "reason": reason},
            ),
            expected_revision=expected_revision,
            changes=changes,
            required={
                "status": thread.status,
                "accept_operation_id": None,
                **({"pending_stage_review": None} if target == "queued" else {}),
            },
        )

    async def items_for(
        self,
        thread_id: str,
        scope: ThreadScope,
        *,
        after_sequence: int = 0,
        limit: int = 200,
        item_type: Literal["cq_decision"] | None = None,
    ) -> list[ThreadItemRecord]:
        await self.recover_item(thread_id, scope)
        if after_sequence < 0 or not 1 <= limit <= 1000:
            raise InvalidRequest("invalid item page", code="thread.items.page_invalid")
        query: MongoDocument = {
            "thread_id": thread_id,
            "sequence": {"$gt": after_sequence},
        }
        if item_type is not None:
            query["type"] = item_type
        rows = (
            await self.items.find(query).sort("sequence", 1).limit(limit).to_list(limit)
        )
        return [await self.decode_item(row) for row in rows]
