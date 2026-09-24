"""Durable batch manifests whose jobs are ordinary queued threads."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, cast

from bson import BSON
from pymongo.errors import DuplicateKeyError

from ..generation.context import PreparedRun
from .models import ThreadCreate, ThreadScope
from .prepared import prepared_payload, prepared_run
from .repository import MongoDocument, ThreadConflict
from .service import ThreadService

PrepareAnnotation = Callable[[str, str, str, Any, Any, ThreadScope], Awaitable[PreparedRun]]
SUMMARY_FIELDS = {"_id": 1, "owner_id": 1, "project_id": 1, "branch": 1,
                  "task": 1, "document_ids": 1, "created_at": 1,
                  "scheduling_state": 1, "schedule_errors": 1}
THREAD_STATUS_FIELDS = {"_id": 1, "branch": 1, "status": 1, "current_draft.item_id": 1,
                        "work.last_error": 1}


def batch_thread_id(batch_id: str, position: int) -> str:
    return f"{batch_id}_{position:03d}"


def batch_state(manifest: MongoDocument, threads: list[MongoDocument | None]) -> MongoDocument:
    items = []
    for position, (document_id, thread) in enumerate(zip(manifest["document_ids"], threads)):
        schedule_error = manifest.get("schedule_errors", {}).get(str(position))
        items.append({
            "document_id": document_id,
            "thread_id": batch_thread_id(manifest["_id"], position),
            "status": thread["status"] if thread else "failed" if schedule_error else "scheduling",
            "draft_item_id": (thread.get("current_draft") or {}).get("item_id") if thread else None,
            "last_error": (thread.get("work") or {}).get("last_error") if thread else schedule_error,
        })
    return {
        "batch_id": manifest["_id"], "branch": manifest["branch"],
        "task": manifest["task"], "created_at": manifest["created_at"],
        "scheduling_state": manifest["scheduling_state"],
        "items": items, "total": len(items),
        "scheduled": sum(item["status"] != "scheduling" for item in items),
        "finished": sum(item["status"] not in {"scheduling", "queued", "running"} for item in items),
    }


class BatchService:
    """Manifest owns frozen inputs; the existing queue owns execution and worker limits."""

    def __init__(self, service: ThreadService) -> None:
        self.service = service
        self.batches = service.repository.threads.database["thread_batches"]

    async def ensure_indexes(self) -> None:
        await self.batches.create_index([
            ("owner_id", 1), ("project_id", 1), ("branch", 1), ("created_at", -1),
        ])
        await self.batches.create_index([
            ("project_id", 1), ("scheduling_state", 1), ("created_at", 1),
        ])

    @staticmethod
    def _scope(batch_id: str, scope: ThreadScope) -> MongoDocument:
        return {"_id": batch_id, **scope.model_dump()}

    async def get(self, batch_id: str, scope: ThreadScope) -> MongoDocument:
        manifest = await self.batches.find_one(self._scope(batch_id, scope))
        if manifest is None:
            raise LookupError("batch not found in owner/project scope")
        return cast(MongoDocument, manifest)

    async def summary(self, batch_id: str, scope: ThreadScope) -> MongoDocument:
        manifest = await self.batches.find_one(self._scope(batch_id, scope), SUMMARY_FIELDS)
        if manifest is None:
            raise LookupError("batch not found in owner/project scope")
        return cast(MongoDocument, manifest)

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
            return await self.reconcile(existing)
        prepared = [await prepare(document_id, branch, intent, selection, personal_prompt, scope)
                    for document_id in document_ids]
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
        manifest = {
            "_id": batch_id, **scope.model_dump(), **identity,
            "prepared": [prepared_payload(run) for run in prepared],
            "scheduling_state": "pending",
            "created_at": datetime.now(UTC),
        }
        if len(BSON.encode(manifest)) > 12_000_000:
            raise ValueError("batch prepared inputs exceed the size limit")
        try:
            await self.batches.insert_one(manifest)
        except DuplicateKeyError:
            manifest = await self.get(batch_id, scope)
            self._check_identity(manifest, scope, identity)
        return await self.reconcile(manifest)

    @staticmethod
    def _check_identity(manifest: MongoDocument, scope: ThreadScope, identity: MongoDocument) -> None:
        if any(manifest.get(key) != value for key, value in {**scope.model_dump(), **identity}.items()):
            raise ThreadConflict("batch ID reused with different scope or frozen request")

    async def reconcile(self, manifest: MongoDocument) -> MongoDocument:
        scope = ThreadScope(project_id=manifest["project_id"], owner_id=manifest["owner_id"])
        for position, payload in enumerate(manifest["prepared"]):
            run = prepared_run(payload)
            if not isinstance(run, PreparedRun):
                raise TypeError("batch contains an unsupported prepared task")
            try:
                await self.service.start(ThreadCreate(
                    **scope.model_dump(), thread_id=batch_thread_id(manifest["_id"], position),
                    task="annotation", branch=manifest["branch"], documents=(run.document,),
                    initial_message=manifest["intent"], lane="batch",
                ), run)
            except (ThreadConflict, LookupError, ValueError) as error:
                await self.batches.update_one({"_id": manifest["_id"]}, {
                    "$set": {f"schedule_errors.{position}": str(error)},
                })
            else:
                await self.batches.update_one({"_id": manifest["_id"]}, {
                    "$unset": {f"schedule_errors.{position}": ""},
                })
        state = await self.status(manifest["_id"], scope)
        if state["scheduled"] == state["total"]:
            current = await self.summary(manifest["_id"], scope)
            scheduling_state = "complete_with_errors" if current.get("schedule_errors") else "complete"
            await self.batches.update_one(self._scope(manifest["_id"], scope), {
                "$set": {"scheduling_state": scheduling_state},
            })
            state["scheduling_state"] = scheduling_state
        return state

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

    async def reconcile_pending(self, project_id: str, limit: int = 20) -> int:
        """Worker startup/tick hook: finish interrupted manifest materialization."""
        manifests = await self.batches.find({
            "project_id": project_id, "scheduling_state": "pending",
        }, SUMMARY_FIELDS).sort("created_at", 1).limit(limit).to_list(limit)
        count = 0
        for manifest in manifests:
            state = await self.status(manifest["_id"], ThreadScope(
                project_id=manifest["project_id"], owner_id=manifest["owner_id"],
            ))
            if state["scheduled"] != state["total"]:
                await self.reconcile(await self.get(manifest["_id"], ThreadScope(
                    project_id=manifest["project_id"], owner_id=manifest["owner_id"],
                )))
                count += 1
            else:
                await self.batches.update_one({"_id": manifest["_id"]}, {
                    "$set": {"scheduling_state": "complete_with_errors" if manifest.get("schedule_errors") else "complete"},
                })
        return count
