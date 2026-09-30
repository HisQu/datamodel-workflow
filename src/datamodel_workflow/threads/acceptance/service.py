"""Revision-checked acceptance with deterministic standalone-Mongo recovery.

The accepted slot is one atomic document containing data, links and provenance.
Its pending version stays hidden from accepted-only readers until the thread audit
is durable. A replacement keeps the previous visible version inside the slot.
"""

from __future__ import annotations

from ...errors import IntegrityViolation, InvalidRequest, ResourceNotFound, stored_data_errors

from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any, cast

from pymongo.errors import DuplicateKeyError
from pydantic import BaseModel, ConfigDict, Field

from ...content_hash import json_sha256
from ...corpus.models import CorpusReadAccessDenied
from ...text_references import DocumentRef, TextSha256
from ..models import AcceptCommand, AcceptedScope, ThreadScope
from ..prepared import CheckFrozenSources
from ..records import ThreadItemRecord, ThreadRecord, stored_thread
from ..repository import MongoDocument, ThreadConflict, ThreadRepository
from .preparation import annotation_record, model_record
from .projection import accepted_projection

AfterStep = Callable[[str], None]


class AcceptanceConflict(ThreadConflict):
    pass


class AcceptedSlotState(BaseModel):
    """Public revision state of an accepted slot, without its example content."""

    model_config = ConfigDict(extra="ignore", strict=True)
    current_revision: int = Field(ge=0)
    pending_operation: bool


class AcceptedRevisionConflict(AcceptanceConflict):
    def __init__(self, current: MongoDocument) -> None:
        super().__init__("accepted revision changed")
        with stored_data_errors():
            self.state = AcceptedSlotState.model_validate(current)


class CandidateLimitExceeded(InvalidRequest):
    """The caller must page or narrow its authorized source set before ranking."""


def _slot_key(scope: MongoDocument) -> str:
    return json_sha256(scope)


def _visible(slot: MongoDocument | None) -> MongoDocument | None:
    if slot is None:
        return None
    if slot.get("pending_operation_id") and not slot.get("published"):
        return cast(MongoDocument | None, slot.get("previous"))
    return cast(MongoDocument | None, slot.get("current"))


def _difference(proposed: MongoDocument, current: MongoDocument | None) -> MongoDocument:
    old = (current or {}).get("content", {})
    new = proposed["content"]
    return {
        "added": sorted(set(new) - set(old)),
        "removed": sorted(set(old) - set(new)),
        "changed": sorted(key for key in set(new) & set(old) if new[key] != old[key]),
        "current_revision": current.get("revision", 0) if current else 0,
    }


class AcceptanceService:
    def __init__(
        self, database: Any, *, check_sources: CheckFrozenSources | None = None,
    ) -> None:
        self.repository = ThreadRepository(database)
        self.slots: Any = database["accepted_results"]
        self.operations: Any = database["acceptance_operations"]
        self.check_sources = check_sources

    async def ensure_indexes(self) -> None:
        await self.repository.ensure_indexes()
        await self.slots.create_index([
            ("scope.project_id", 1), ("scope.branch", 1), ("scope.task", 1),
            ("scope.snapshot_sha256", 1), ("scope.document.corpus_id", 1),
            ("scope.document.document_id", 1),
            ("scope.document.revision", 1), ("scope.document.text_sha256", 1),
        ])
        await self.operations.create_index([
            ("project_id", 1), ("owner_id", 1), ("state", 1),
            ("created_at", 1),
        ])

    async def accepted_only(self, scope: AcceptedScope) -> MongoDocument | None:
        slot = await self.slots.find_one({"_id": _slot_key(scope.model_dump(mode="json"))})
        return accepted_projection(_visible(slot), scope.task)

    async def accepted_state(self, scope: AcceptedScope) -> MongoDocument | None:
        """Visible slot identity without loading or disclosing shared example content."""
        slot = await self.slots.find_one(
            {"_id": _slot_key(scope.model_dump(mode="json"))},
            {"current.revision": 1, "current.provenance": 1,
             "previous.revision": 1, "previous.provenance": 1,
             "pending_operation_id": 1, "published": 1},
        )
        return _visible(slot)

    async def accepted_many(
        self, scopes: Sequence[AcceptedScope],
    ) -> list[MongoDocument | None]:
        """Load up to 100 exact accepted slots in one read, preserving input order."""
        if len(scopes) > 100:
            raise InvalidRequest("accepted batch exceeds 100 document scopes")
        if not scopes:
            return []
        keys = [_slot_key(scope.model_dump(mode="json")) for scope in scopes]
        rows = await self.slots.find(
            {"_id": {"$in": list(dict.fromkeys(keys))}},
            {"current": 1, "previous": 1, "pending_operation_id": 1, "published": 1},
        ).limit(len(set(keys))).to_list(len(set(keys)))
        visible = {row["_id"]: _visible(row) for row in rows}
        return [accepted_projection(visible.get(key), scope.task)
                for key, scope in zip(keys, scopes)]

    async def eligible_document_refs(
        self, *, project_id: str, branch: str, task: str,
        snapshot_sha256: TextSha256, corpus_id: str, limit: int = 1000,
    ) -> list[DocumentRef]:
        """Cheap candidate IDs; caller intersects current authorized source revisions."""
        if not 1 <= limit <= 10000:
            raise InvalidRequest("candidate limit must be between 1 and 10000")
        query = {
            "scope.project_id": project_id, "scope.branch": branch,
            "scope.task": task, "scope.snapshot_sha256": snapshot_sha256,
            "scope.document.corpus_id": corpus_id,
            "$or": [
                {"pending_operation_id": None, "current": {"$ne": None}},
                {"pending_operation_id": {"$ne": None}, "published": True,
                 "current": {"$ne": None}},
                {"pending_operation_id": {"$ne": None}, "published": False,
                 "previous": {"$ne": None}},
            ],
        }
        rows = await self.slots.find(query, {"scope.document": 1}).limit(limit + 1).to_list(None)
        if len(rows) > limit:
            raise CandidateLimitExceeded(
                f"more than {limit} accepted candidates; narrow or page before ranking"
            )
        with stored_data_errors():
            return [DocumentRef.model_validate(row["scope"]["document"]) for row in rows]

    async def accept(
        self, command: AcceptCommand, *, after_step: AfterStep | None = None,
    ) -> MongoDocument:
        """Idempotent by operation ID and draft revision; `after_step` injects crashes."""
        operation = await self._prepare(command, "annotation")
        if after_step:
            after_step("prepared")
        return await self._finish(operation, command, after_step=after_step)

    async def share_model(
        self, command: AcceptCommand, *, after_step: AfterStep | None = None,
    ) -> MongoDocument:
        """Explicitly share one exact reviewed model as a research example."""
        operation = await self._prepare(command, "datamodel")
        if after_step:
            after_step("prepared")
        return await self._finish(operation, command, after_step=after_step)

    async def recover(
        self, operation_id: str, scope: ThreadScope, *,
        after_step: AfterStep | None = None,
    ) -> MongoDocument:
        operation = await self.operations.find_one({
            "_id": operation_id, "project_id": scope.project_id,
            "owner_id": scope.owner_id,
        })
        if operation is None:
            raise ResourceNotFound("acceptance operation not found in owner/project scope")
        with stored_data_errors():
            command = AcceptCommand.model_validate(operation["command"])
        try:
            return await self._finish(operation, command, after_step=after_step)
        except CorpusReadAccessDenied as error:
            # The pending model slot stays hidden; another owner's recovery continues.
            raise AcceptanceConflict("model example source access is no longer current") from error

    async def recover_pending(
        self, scope: ThreadScope, *, limit: int = 100,
    ) -> list[MongoDocument]:
        """Replay only this owner's prepared operations after a process restart."""
        if not 1 <= limit <= 1000:
            raise InvalidRequest("recovery batch limit must be between 1 and 1000")
        operations = await self.operations.find({
            "project_id": scope.project_id, "owner_id": scope.owner_id,
            "state": {"$in": ["prepared", "finalizing"]},
        }).sort("created_at", 1).limit(limit).to_list(limit)
        outcomes: list[MongoDocument] = []
        for operation in operations:
            try:
                outcomes.append(await self.recover(operation["_id"], scope))
            except AcceptanceConflict:
                # Skip stale operations and temporarily unavailable source grants.
                continue
        return outcomes

    async def _prepare(
        self, command: AcceptCommand, task: str,
    ) -> MongoDocument:
        """Replay an exact operation or journal the task's checked record."""
        request = command.model_dump(mode="json")
        fingerprint = json_sha256(request)
        existing = await self.operations.find_one({"_id": command.operation_id})
        if existing is not None:
            if existing["fingerprint"] != fingerprint or existing["scope"]["task"] != task:
                raise AcceptanceConflict("operation ID reused with different command")
            return cast(MongoDocument, existing)
        try:
            scope, record = (
                await annotation_record(self.repository, command)
                if task == "annotation"
                else await model_record(self.repository, command, self.check_sources)
            )
        except ThreadConflict as error:
            # An identical caller may have finished preparing while this one read.
            existing = await self.operations.find_one({"_id": command.operation_id})
            if (existing is not None and existing["fingerprint"] == fingerprint
                    and existing["scope"]["task"] == task):
                return cast(MongoDocument, existing)
            raise AcceptanceConflict(str(error), error.current) from error
        operation = {
            "_id": command.operation_id, "project_id": command.project_id,
            "owner_id": command.owner_id, "fingerprint": fingerprint,
            "command": request, "scope": scope, "record": record,
            "state": "prepared", "created_at": datetime.now(UTC),
        }
        try:
            await self.operations.insert_one(operation)
        except DuplicateKeyError:
            existing = await self.operations.find_one({"_id": command.operation_id})
            if (existing is None or existing["fingerprint"] != fingerprint
                    or existing["scope"]["task"] != task):
                raise AcceptanceConflict("operation ID reused with different command")
            return cast(MongoDocument, existing)
        return operation
    async def _check_model_sources(
        self, operation: MongoDocument, command: AcceptCommand,
    ) -> None:
        if self.check_sources is None:
            raise CorpusReadAccessDenied("current corpus check is unavailable")
        stored = operation["record"]["provenance"]["evidence_documents"]
        with stored_data_errors():
            references = tuple(DocumentRef.model_validate(value) for value in stored)
        if not references or command.document not in references:
            raise AcceptanceConflict("model example evidence is incomplete")
        await self.check_sources(self.repository, command, references)

    async def _accepted_audit(self, thread: ThreadRecord, operation_id: str) -> ThreadItemRecord | None:
        item = await self.repository.item_for(thread, f"{operation_id}:accepted")
        if item is not None and (item.type != "accepted" or item.body.get("operation_id") != operation_id):
            raise IntegrityViolation("accepted audit differs from its operation")
        return item

    async def _check_unpublished_sources(
        self, operation: MongoDocument, command: AcceptCommand,
    ) -> None:
        slot_id = _slot_key(operation["scope"])
        if operation["scope"]["task"] == "datamodel":
            slot = await self.slots.find_one({"_id": slot_id})
            if not (slot and slot.get("pending_operation_id") == command.operation_id
                    and slot.get("published") is True):
                await self._check_model_sources(operation, command)

    async def _claim_acceptance(
        self, command: AcceptCommand, expected_status: str, *, after_step: AfterStep | None,
    ) -> ThreadRecord:
        thread = await self.repository.get(command.thread_id, command)
        if thread.pending_item:
            await self.repository.recover_item(command.thread_id, command)
            thread = await self.repository.get(command.thread_id, command)
        if thread.accept_operation_id is None and thread.status == expected_status:
            claimed = await self.repository.threads.update_one(
                {**self.repository._scope(command.thread_id, command),
                 "revision": thread.revision, "status": expected_status,
                 "current_draft": {"item_id": command.draft_item_id,
                                   "revision": command.draft_revision},
                 "accept_operation_id": None, "pending_item": None},
                {"$set": {"accept_operation_id": command.operation_id},
                 "$inc": {"revision": 1}},
            )
            if claimed.matched_count:
                thread = await self.repository.get(command.thread_id, command)
                if after_step:
                    after_step("claimed")
            else:
                thread = await self.repository.get(command.thread_id, command)
        return thread

    async def _write_pending_slot(
        self, operation: MongoDocument, command: AcceptCommand, *, after_step: AfterStep | None,
    ) -> bool:
        """Return False only when the existing slot CAS must be retried."""
        slot_id = _slot_key(operation["scope"])
        slot = await self.slots.find_one({"_id": slot_id})
        target_revision = command.expected_accepted_revision + 1
        if not (slot and slot.get("pending_operation_id") == command.operation_id):
            prior = _visible(slot)
            actual_revision = slot["revision"] if slot else 0
            if actual_revision != command.expected_accepted_revision or (slot and slot.get("pending_operation_id")):
                conflict = _difference(operation["record"], slot["current"] if slot else None)
                conflict["current_revision"] = actual_revision
                conflict["pending_operation"] = bool(slot and slot.get("pending_operation_id"))
                await self.operations.update_one({"_id": command.operation_id},
                                                 {"$set": {"state": "conflict", "conflict": conflict}})
                await self.repository.threads.update_one(
                    {**self.repository._scope(command.thread_id, command),
                     "accept_operation_id": command.operation_id},
                    {"$set": {"accept_operation_id": None}},
                )
                raise AcceptedRevisionConflict(conflict)
            new_current = {**operation["record"], "revision": target_revision,
                           "accepted_at": datetime.now(UTC)}
            replacement = {
                "scope": operation["scope"], "revision": target_revision,
                "current": new_current, "previous": prior,
                "pending_operation_id": command.operation_id, "published": False,
            }
            if slot is None:
                try:
                    await self.slots.insert_one({"_id": slot_id, **replacement})
                except DuplicateKeyError:
                    return False
            else:
                updated = await self.slots.update_one(
                    {"_id": slot_id, "revision": command.expected_accepted_revision,
                     "pending_operation_id": None}, {"$set": replacement}
                )
                if not updated.matched_count:
                    return False
            if after_step:
                after_step("slot_written")
        return True

    async def _record_acceptance_audit(
        self, operation: MongoDocument, command: AcceptCommand,
        expected_status: str, *, after_step: AfterStep | None,
    ) -> None:
        target_revision = command.expected_accepted_revision + 1
        thread = await self.repository.get(command.thread_id, command)
        audit_id = f"{command.operation_id}:accepted"
        audit = await self._accepted_audit(thread, command.operation_id)
        if audit is None and thread.status == expected_status:
            try:
                await self.repository._record(
                    command.thread_id, command, item_id=audit_id, kind="accepted",
                    body={"operation_id": command.operation_id, "scope": operation["scope"],
                          "accepted_revision": target_revision,
                          "draft_item_id": command.draft_item_id},
                    expected_revision=thread.revision,
                    changes={},
                     required={"status": expected_status,
                               "accept_operation_id": command.operation_id},
                )
            except ThreadConflict:
                await self.repository.recover_item(command.thread_id, command)
                if await self._accepted_audit(thread, command.operation_id) is None:
                    raise
            if after_step:
                after_step("audit_written")

    async def _finish(
        self, operation: MongoDocument, command: AcceptCommand, *,
        after_step: AfterStep | None = None,
    ) -> MongoDocument:
        latest = await self.operations.find_one({
            "_id": command.operation_id, "project_id": command.project_id,
            "owner_id": command.owner_id,
        })
        if latest is None:
            raise IntegrityViolation("acceptance operation disappeared")
        operation = cast(MongoDocument, latest)
        task = operation["scope"]["task"]
        if task not in {"annotation", "datamodel"}:
            raise AcceptanceConflict("unsupported accepted example task")
        if operation["state"] == "complete":
            await self.slots.update_one(
                {"_id": _slot_key(operation["scope"]),
                 "pending_operation_id": command.operation_id},
                {"$set": {"pending_operation_id": None, "previous": None}},
            )
            return cast(MongoDocument, operation["result"])
        if operation["state"] == "finalizing":
            return await self._finalize(operation, command, after_step=after_step)
        if operation["state"] == "conflict":
            conflict = operation.get("conflict")
            if isinstance(conflict, dict) and "current_revision" in conflict:
                raise AcceptedRevisionConflict(conflict)
            raise AcceptanceConflict("acceptance previously conflicted",
                                     stored_thread(conflict) if isinstance(conflict, dict) else None)
        await self._check_unpublished_sources(operation, command)
        expected_status = "accepted" if task == "datamodel" else "needs_review"
        thread = await self._claim_acceptance(command, expected_status, after_step=after_step)
        if thread.accept_operation_id != command.operation_id:
            if thread.status == "accepted" and await self._accepted_audit(thread, command.operation_id):
                return await self._complete(operation, command, after_step=after_step)
            if thread.accept_operation_id is None:
                await self.operations.update_one(
                    {"_id": command.operation_id, "state": "prepared"},
                    {"$set": {"state": "conflict", "conflict": thread.storage_document()}},
                )
            raise AcceptanceConflict("draft changed, cancellation won, or another accept claimed", thread)
        if not await self._write_pending_slot(operation, command, after_step=after_step):
            return await self._finish(operation, command, after_step=after_step)
        await self._record_acceptance_audit(
            operation, command, expected_status, after_step=after_step,
        )
        result = await self._complete(operation, command, after_step=after_step)
        if after_step:
            after_step("completed")
        return result

    async def _publish_slot(
        self, operation: MongoDocument, command: AcceptCommand,
        thread: ThreadRecord, slot: MongoDocument, *, after_step: AfterStep | None,
    ) -> None:
        slot_id = _slot_key(operation["scope"])
        task = operation["scope"]["task"]
        if task == "datamodel" and not slot.get("published"):
            await self._check_model_sources(operation, command)
        published = await self.slots.update_one(
            {"_id": slot_id, "pending_operation_id": command.operation_id},
            {"$set": {"published": True}},
        )
        if (thread.status == "needs_review" or task == "datamodel") and not published.matched_count:
            latest_slot = await self.slots.find_one({"_id": slot_id})
            if (latest_slot is None or latest_slot.get("published") is not True
                    or latest_slot.get("current", {}).get("provenance", {}).get(
                        "operation_id") != command.operation_id):
                raise AcceptanceConflict("accepted slot disappeared before publication")
        if after_step:
            after_step("published")

    async def _finalize_thread(
        self, operation: MongoDocument, command: AcceptCommand,
        thread: ThreadRecord, *, after_step: AfterStep | None,
    ) -> None:
        task = operation["scope"]["task"]
        if thread.status == "needs_review":
            changed = await self.repository.threads.update_one(
                {**self.repository._scope(command.thread_id, command),
                 "status": "needs_review", "accept_operation_id": command.operation_id},
                {"$set": {"status": "accepted", "accept_operation_id": None,
                          "updated_at": datetime.now(UTC)},
                 "$inc": {"revision": 1}},
            )
            if not changed.matched_count:
                current_thread = await self.repository.get(command.thread_id, command)
                if (current_thread.status != "accepted"
                        or current_thread.accept_operation_id is not None
                        or not current_thread.is_current_draft(command.draft_item_id, command.draft_revision)):
                    raise AcceptanceConflict("thread changed while finalizing acceptance")
            if after_step:
                after_step("status_accepted")
        elif task == "datamodel" and thread.accept_operation_id == command.operation_id:
            changed = await self.repository.threads.update_one(
                {**self.repository._scope(command.thread_id, command),
                 "revision": thread.revision, "status": "accepted",
                 "current_draft": {"item_id": command.draft_item_id,
                                   "revision": command.draft_revision},
                 "accept_operation_id": command.operation_id},
                {"$set": {"accept_operation_id": None,
                          "updated_at": datetime.now(UTC)},
                 "$inc": {"revision": 1}},
            )
            if not changed.matched_count:
                raise AcceptanceConflict("reviewed model changed while finalizing share")
            if after_step:
                after_step("share_finalized")

    async def _complete(
        self, operation: MongoDocument, command: AcceptCommand, *,
        after_step: AfterStep | None = None,
    ) -> MongoDocument:
        slot_id = _slot_key(operation["scope"])
        await self.repository.recover_item(command.thread_id, command)
        thread = await self.repository.get(command.thread_id, command)
        audit = await self._accepted_audit(thread, command.operation_id)
        task = operation["scope"]["task"]
        if audit is None or thread.status not in {"needs_review", "accepted"}:
            raise AcceptanceConflict("acceptance audit is not durable")
        if (task == "datamodel" and (
            thread.status != "accepted"
            or not thread.is_current_draft(command.draft_item_id, command.draft_revision)
            or thread.accept_operation_id not in {None, command.operation_id}
        )):
            raise AcceptanceConflict("reviewed model changed while sharing")
        slot = await self.slots.find_one({"_id": slot_id})
        current = slot.get("current", {}) if slot else {}
        if (slot is None or slot.get("scope") != operation["scope"]
                or slot.get("revision") != command.expected_accepted_revision + 1
                or current.get("provenance", {}).get("operation_id") != command.operation_id):
            latest = await self.operations.find_one({"_id": command.operation_id})
            if latest is not None and latest.get("state") in {"finalizing", "complete"}:
                return await self._finalize(cast(MongoDocument, latest), command,
                                            after_step=after_step)
            raise AcceptanceConflict("accepted slot no longer matches the operation")
        await self._publish_slot(operation, command, thread, slot, after_step=after_step)
        await self._finalize_thread(operation, command, thread, after_step=after_step)
        result = {"operation_id": command.operation_id,
                  "accepted_revision": command.expected_accepted_revision + 1,
                  "scope": operation["scope"]}
        recorded = await self.operations.update_one(
            {"_id": command.operation_id, "project_id": command.project_id,
             "owner_id": command.owner_id, "state": {"$in": ["prepared", "finalizing"]}},
            {"$set": {"state": "finalizing", "result": result}},
        )
        if not recorded.matched_count:
            latest = await self.operations.find_one({"_id": command.operation_id})
            if latest is None or latest.get("state") != "complete" or latest.get("result") != result:
                raise AcceptanceConflict("operation changed while finalizing acceptance")
            return result
        if after_step:
            after_step("finalizing")
        return await self._finalize({**operation, "result": result}, command,
                                    after_step=after_step)

    async def _finalize(
        self, operation: MongoDocument, command: AcceptCommand, *,
        after_step: AfterStep | None = None,
    ) -> MongoDocument:
        await self.slots.update_one(
            {"_id": _slot_key(operation["scope"]),
             "pending_operation_id": command.operation_id},
            {"$set": {"pending_operation_id": None, "previous": None}},
        )
        if after_step:
            after_step("slot_finalized")
        await self.operations.update_one(
            {"_id": command.operation_id, "project_id": command.project_id,
             "owner_id": command.owner_id, "state": "finalizing"},
            {"$set": {"state": "complete"}},
        )
        return cast(MongoDocument, operation["result"])
