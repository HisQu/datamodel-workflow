"""Durable batch manifests whose jobs are ordinary queued threads."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, cast

from pymongo.errors import DuplicateKeyError
from pymongo.write_concern import WriteConcern

from ..generation.context import PreparedRun
from .models import ThreadCreate, ThreadScope
from .prepared import make_attempt, prepared_payload
from .queue import queued_work
from .repository import MongoDocument, ThreadConflict, check_document_budget
from .service import ThreadService

PrepareAnnotation = Callable[[str, str, str, Any, Any, ThreadScope], Awaitable[PreparedRun]]
SUMMARY_FIELDS = {"_id": 1, "owner_id": 1, "project_id": 1, "branch": 1,
                  "task": 1, "document_ids": 1, "created_at": 1}
THREAD_STATUS_FIELDS = {"_id": 1, "branch": 1, "status": 1, "current_draft.item_id": 1,
                        "work.last_error": 1, "work.ready": 1}


def batch_thread_id(batch_id: str, position: int) -> str:
    return f"{batch_id}_{position:03d}"


def batch_state(manifest: MongoDocument, threads: list[MongoDocument | None]) -> MongoDocument:
    items = []
    for position, (document_id, thread) in enumerate(zip(manifest["document_ids"], threads)):
        if thread is None or not (thread.get("work") or {}).get("ready"):
            raise RuntimeError("committed batch child is missing executable work")
        items.append({
            "document_id": document_id,
            "thread_id": batch_thread_id(manifest["_id"], position),
            "status": thread["status"],
            "draft_item_id": (thread.get("current_draft") or {}).get("item_id"),
            "last_error": (thread.get("work") or {}).get("last_error"),
        })
    return {
        "batch_id": manifest["_id"], "branch": manifest["branch"],
        "task": manifest["task"], "created_at": manifest["created_at"],
        "items": items, "total": len(items),
        "finished": sum(item["status"] not in {"queued", "running"} for item in items),
    }


class BatchService:
    """One atomic manifest/child publication; each child owns its frozen work."""

    def __init__(self, service: ThreadService) -> None:
        self.service = service
        self.batches = service.repository.threads.database["thread_batches"]

    async def ensure_indexes(self) -> None:
        await self.batches.create_index([
            ("owner_id", 1), ("project_id", 1), ("branch", 1), ("created_at", -1),
        ])

    @staticmethod
    def _scope(batch_id: str, scope: ThreadScope) -> MongoDocument:
        return {"_id": batch_id, **scope.model_dump()}

    async def summary(self, batch_id: str, scope: ThreadScope) -> MongoDocument:
        manifest = await self.batches.find_one(self._scope(batch_id, scope), SUMMARY_FIELDS)
        if manifest is None:
            raise LookupError("batch not found in owner/project scope")
        return cast(MongoDocument, manifest)

    @staticmethod
    def _validate_prepared(prepared: list[PreparedRun], document_ids: list[str],
                           scope: ThreadScope, intent: str, selection: Any) -> None:
        if any(run.document.document_id != document_id for run, document_id in zip(prepared, document_ids)):
            raise ValueError("prepared source does not match requested document")
        first = prepared[0]
        if any(
            run.document.project_id != scope.project_id or run.intent != intent
            or run.selection != selection or run.snapshot != first.snapshot
            or run.configuration_sha256 != first.configuration_sha256
            or run.prompt_sha256 != first.prompt_sha256
            for run in prepared
        ):
            raise ValueError("batch inputs must share owner scope, intent, model and frozen configuration")

    def _child_documents(self, batch_id: str, scope: ThreadScope, branch: str,
                         intent: str, prepared: list[PreparedRun], at: datetime
                         ) -> list[tuple[MongoDocument, MongoDocument, MongoDocument]]:
        repository = self.service.repository
        children = []
        for position, run in enumerate(prepared):
            payload = prepared_payload(run)
            thread_id = batch_thread_id(batch_id, position)
            request = ThreadCreate(
                **scope.model_dump(), thread_id=thread_id, task="annotation",
                branch=branch, documents=(run.document,), initial_message=intent,
                lane="batch",
            )
            thread, first = repository.initial_documents(request, at)
            attempt = make_attempt(run, (first["item_id"],))
            body, changes = repository.attempt_state(attempt,
                queued_work(payload, self.service.policy, at))
            thread.update({
                "revision": 2, "next_sequence": 3, "pending_item": None,
                **changes,
            })
            audit = repository.item_document(thread_id, attempt.attempt_id, 2,
                "attempt", body, at)
            check_document_budget(thread)
            check_document_budget(audit)
            children.append((thread, first, audit))
        return children

    async def start(
        self, *, batch_id: str, scope: ThreadScope, branch: str, intent: str,
        document_ids: list[str], selection: Any, personal_prompt: Any,
        prepare: PrepareAnnotation,
    ) -> MongoDocument:
        identity = {
            "branch": branch, "task": "annotation", "intent": intent,
            "document_ids": document_ids,
            "selection": selection.model_dump(mode="json"),
            "personal_prompt": personal_prompt.model_dump(mode="json") if personal_prompt else None,
        }
        existing = await self.batches.find_one({"_id": batch_id})
        if existing is not None:
            self._check_identity(existing, scope, identity)
            return await self.status(batch_id, scope)
        prepared = [await prepare(document_id, branch, intent, selection, personal_prompt, scope)
                    for document_id in document_ids]
        self._validate_prepared(prepared, document_ids, scope, intent, selection)
        repository = self.service.repository
        at = datetime.now(UTC)
        children = self._child_documents(batch_id, scope, branch, intent, prepared, at)
        manifest = {
            "_id": batch_id, **scope.model_dump(), **identity,
            "created_at": at,
        }

        async def publish(session: Any) -> None:
            await self.batches.insert_one(manifest, session=session)
            for thread, first, audit in children:
                await repository.threads.insert_one(thread, session=session)
                await repository.items.insert_one(first, session=session)
                await repository.items.insert_one(audit, session=session)

        try:
            async with self.batches.database.client.start_session() as session:
                await session.with_transaction(publish, write_concern=WriteConcern("majority"))
        except DuplicateKeyError as error:
            manifest = await self.batches.find_one({"_id": batch_id})
            if manifest is None:
                raise ThreadConflict("batch child ID already exists") from error
            self._check_identity(manifest, scope, identity)
        return await self.status(batch_id, scope)

    @staticmethod
    def _check_identity(manifest: MongoDocument, scope: ThreadScope, identity: MongoDocument) -> None:
        if any(manifest.get(key) != value for key, value in {**scope.model_dump(), **identity}.items()):
            raise ThreadConflict("batch ID reused with different scope or frozen request")

    async def status(self, batch_id: str, scope: ThreadScope) -> MongoDocument:
        manifest = await self.summary(batch_id, scope)
        return (await self._states([manifest], scope))[0]

    async def _states(self, manifests: list[MongoDocument], scope: ThreadScope) -> list[MongoDocument]:
        if not manifests:
            return []
        ids = [batch_thread_id(manifest["_id"], position)
               for manifest in manifests for position in range(len(manifest["document_ids"]))]
        rows = await self.service.repository.threads.find({
            "_id": {"$in": ids}, **scope.model_dump(), "lane": "batch",
        }, THREAD_STATUS_FIELDS).to_list(len(ids))
        by_id = {row["_id"]: row for row in rows}
        results = []
        for manifest in manifests:
            children = []
            for position in range(len(manifest["document_ids"])):
                row = by_id.get(batch_thread_id(manifest["_id"], position))
                children.append(row if row and row["branch"] == manifest["branch"] else None)
            results.append(batch_state(manifest, children))
        return results

    async def list_for(self, scope: ThreadScope, branch: str | None = None) -> list[MongoDocument]:
        query = {**scope.model_dump(), **({"branch": branch} if branch else {})}
        manifests = await self.batches.find(query, SUMMARY_FIELDS).sort("created_at", -1).limit(50).to_list(50)
        return await self._states(manifests, scope)
