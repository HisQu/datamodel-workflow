"""Durable scheduling on the thread document, using the existing audited CAS writes."""

from __future__ import annotations

from .repository import AuditItem

from datamodel_workflow.core.errors import IntegrityViolation

from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta, UTC
from dataclasses import dataclass
from typing import Literal
from uuid import uuid4

from ..generation.modelling_checkpoint import ModellingCheckpoint
from ..extraction.prepared import PreparedExtractionRun
from ..extraction.release import require_current_provenance_mapping, release_reference
from .config import WorkerPolicy
from datamodel_workflow.threads.models import Attempt, Draft, transition_status
from datamodel_workflow.core.scopes import ThreadScope
from .records import ThreadRecord
from .prepared import PreparedWork
from .preparation_storage import StoredPreparedWork
from .repository import (
    DraftCompletion,
    MongoDocument,
    ThreadConflict,
    ThreadRepository,
    ThreadRevisionConflict,
)


def now_utc() -> datetime:
    return datetime.now(UTC)


def scope_of(thread: ThreadRecord) -> ThreadScope:
    return ThreadScope(project_id=thread.project_id, owner_id=thread.owner_id)


def queued_work(
    prepared: PreparedWork | StoredPreparedWork,
    policy: WorkerPolicy,
    at: datetime,
    *,
    ready: bool = True,
) -> MongoDocument:
    return {
        "prepared": prepared,
        "not_before": at,
        "deadline": at + timedelta(seconds=policy.rate_limit_deadline_seconds),
        "deferrals": 0,
        "token": None,
        "ready": ready,
    }


@dataclass(frozen=True)
class QueueSchedule:
    """Scheduling policy and initial readiness for one frozen attempt."""

    policy: WorkerPolicy
    at: datetime | None = None
    ready: bool = True


class ThreadQueue:
    """No second job collection: state, prepared input and attempt token move together."""

    def __init__(self, repository: ThreadRepository) -> None:
        self.repository = repository

    async def require_executable_release(
        self,
        claimed: ThreadRecord,
        prepared: PreparedWork,
    ) -> None:
        """Check released work against its scoped authority before dispatch."""
        if not isinstance(prepared, PreparedExtractionRun) or prepared.release is None:
            return
        from .extraction_releases import ExtractionReleases

        release = await ExtractionReleases(self.repository.threads.database).get(
            scope_of(claimed),
            prepared.release.release_sha256,
            branch=claimed.branch,
        )
        if prepared.release != release_reference(release):
            raise IntegrityViolation(
                "queued extraction differs from its exact release authority"
            )
        require_current_provenance_mapping(release)

    async def ensure_indexes(self) -> None:
        await self.repository.ensure_indexes()
        await self.repository.threads.create_index(
            [
                ("status", 1),
                ("work.not_before", 1),
                ("lane", 1),
                ("created_at", 1),
            ]
        )

    async def enqueue(
        self,
        thread_id: str,
        scope: ThreadScope,
        attempt: Attempt,
        prepared: PreparedWork | StoredPreparedWork,
        expected_revision: int,
        *,
        schedule: QueueSchedule,
    ) -> None:
        at = schedule.at or now_utc()
        # One append reserves both the immutable attempt and its executable input.
        await self.repository.add_attempt(
            thread_id,
            scope,
            attempt,
            expected_revision,
            work=queued_work(prepared, schedule.policy, at, ready=schedule.ready),
        )

    async def claim(
        self,
        *,
        prefer_batch: bool = False,
        at: datetime | None = None,
    ) -> ThreadRecord | None:
        at = at or now_utc()
        # Bounded contention retry; fairness is a scheduler policy, not a second queue.
        for _ in range(4):
            candidate = None
            for lane in (
                ("batch", "interactive") if prefer_batch else ("interactive", "batch")
            ):
                candidate = await self.repository.threads.find_one(
                    {
                        "status": "queued",
                        "lane": lane,
                        "work.not_before": {"$lte": at},
                        "work.attempt_item_id": {"$exists": True},
                        "work.ready": True,
                        "accept_operation_id": None,
                    },
                    sort=[("work.not_before", 1), ("created_at", 1), ("_id", 1)],
                )
                if candidate is not None:
                    break
            if candidate is None:
                return None
            candidate = await self.repository.decode_thread(candidate)
            scope = scope_of(candidate)
            token = uuid4().hex
            try:
                await self.repository.record_item(
                    candidate.thread_id,
                    scope,
                    item=AuditItem(
                        item_id=token,
                        kind="status",
                        body={
                            "from": "queued",
                            "to": "running",
                            "attempt_token": token,
                        },
                    ),
                    expected_revision=candidate.revision,
                    changes={"status": "running", "work.token": token},
                    required={
                        "status": "queued",
                        "current_attempt_id": candidate.current_attempt_id,
                        "accept_operation_id": None,
                    },
                )
                return await self.repository.get(candidate.thread_id, scope)
            except ThreadConflict:
                continue
        return None

    async def finish(
        self,
        claimed: ThreadRecord,
        content: MongoDocument,
        *,
        valid: bool,
    ) -> bool:
        token = claimed.require_claim_token()
        draft = Draft(
            attempt_id=claimed.require_attempt_id(),
            revision=1,
            content=content,
        )

        async def record(current: ThreadRecord) -> None:
            await self.repository.add_draft(
                current.thread_id,
                scope_of(current),
                draft,
                current.revision,
                item_id=f"{token}:draft",
                completion=DraftCompletion(
                    token, "needs_review" if valid else "needs_input"
                ),
            )

        return await self._commit_claimed_outcome(claimed, record)

    async def checkpoints(
        self,
        thread_id: str,
        scope: ThreadScope,
        attempt_id: str,
    ) -> tuple[ModellingCheckpoint, ...]:
        """Load the exact saved prefix for one attempt, never another run's stages."""
        thread = await self.repository.get(thread_id, scope)
        if thread.current_attempt_id != attempt_id:
            raise ThreadConflict("checkpoint attempt is no longer current", thread)
        await self.repository.recover_item(thread_id, scope)
        rows = await self.repository.checkpoint_items(thread, attempt_id)
        leaves = tuple(row.body for row in rows if row.type == "stage_checkpoint")
        if len(leaves) != len(rows):
            raise IntegrityViolation("checkpoint prefix contains another audit kind")
        head = thread.require_work().checkpoint_head
        if bool(leaves) != bool(head) or (
            head
            and (
                rows[-1].item_id != head.item_id
                or leaves[-1].checkpoint_sha256 != head.checkpoint_sha256
                or leaves[-1].ordinal != head.ordinal
            )
        ):
            raise IntegrityViolation(
                "checkpoint chain differs from the current attempt"
            )
        return leaves

    async def checkpoint(
        self,
        claimed: ThreadRecord,
        leaf: ModellingCheckpoint,
        *,
        pause_after: bool,
        active_seconds_used: float,
    ) -> bool:
        """Append one valid leaf; a review gate and its leaf share the audited CAS."""
        token = claimed.require_claim_token()
        attempt_id = claimed.require_attempt_id()
        attempt = await self.repository.item_for(claimed, attempt_id)
        if attempt is None or attempt.type != "attempt":
            raise IntegrityViolation("checkpoint has no frozen attempt audit")
        if (
            leaf.run_id != attempt_id
            or leaf.input_sha256 != attempt.body.input_sha256
            or leaf.prompt_sha256 != attempt.body.prompt_sha256
            or active_seconds_used < 0
        ):
            raise IntegrityViolation("checkpoint differs from the frozen attempt")
        item_id = f"{attempt_id}:checkpoint:{leaf.ordinal}"

        async def record(current: ThreadRecord) -> None:
            previous = current.require_work().checkpoint_head
            if (
                leaf.ordinal != (previous.ordinal + 1 if previous else 0)
                or leaf.previous_checkpoint_sha256
                != (previous.checkpoint_sha256 if previous else None)
                or active_seconds_used < current.require_work().active_seconds_used
            ):
                raise ThreadConflict(
                    "checkpoint does not extend the current prefix", current
                )
            head = {
                "item_id": item_id,
                "checkpoint_sha256": leaf.checkpoint_sha256,
                "ordinal": leaf.ordinal,
            }
            changes: MongoDocument = {
                "work.checkpoint_head": head,
                "work.active_seconds_used": active_seconds_used,
            }
            if pause_after:
                changes.update(
                    {
                        "status": "needs_review",
                        "work.token": None,
                        "work.paused_claim_token": token,
                        "current_draft": None,
                        "pending_stage_review": {
                            "attempt_id": attempt_id,
                            "stage_id": leaf.stage.stage_id,
                            "checkpoint_item_id": item_id,
                            "checkpoint_sha256": leaf.checkpoint_sha256,
                        },
                    }
                )
            await self.repository.record_item(
                current.thread_id,
                scope_of(current),
                item=AuditItem(
                    item_id=item_id,
                    kind="stage_checkpoint",
                    body=leaf.model_dump(mode="json"),
                ),
                expected_revision=current.revision,
                changes=changes,
                required={
                    "status": "running",
                    "current_attempt_id": attempt_id,
                    "work.token": token,
                    "work.checkpoint_head": (
                        previous.model_dump(mode="json") if previous else None
                    ),
                    "pending_stage_review": None,
                    "accept_operation_id": None,
                },
            )

        return await self._commit_claimed_outcome(claimed, record)

    async def fail(self, claimed: ThreadRecord, reason: str) -> bool:
        return await self._outcome(claimed, "failed", reason, {})

    async def needs_input(self, claimed: ThreadRecord, reason: str) -> bool:
        return await self._outcome(claimed, "needs_input", reason, {})

    async def defer(
        self,
        claimed: ThreadRecord,
        *,
        policy: WorkerPolicy,
        retry_after: float | None,
        at: datetime | None = None,
    ) -> bool:
        current = await self._current_claim(claimed)
        if current is None:
            return False
        at = at or now_utc()
        work = current.require_work()
        due = at + timedelta(
            seconds=max(policy.rate_limit_delay_seconds, retry_after or 0)
        )
        deadline = work.deadline.replace(tzinfo=UTC)
        if work.deferrals >= policy.max_rate_limit_deferrals or due > deadline:
            return await self.fail(claimed, "rate_limit_budget_exhausted")
        return await self._outcome(
            claimed,
            "queued",
            "rate_limited",
            {
                "work.not_before": due,
                "work.deferrals": work.deferrals + 1,
            },
        )

    async def _current_claim(self, claimed: ThreadRecord) -> ThreadRecord | None:
        current = await self.repository.get(claimed.thread_id, scope_of(claimed))
        if (
            current.status != "running"
            or current.current_attempt_id != claimed.current_attempt_id
            or (current.work.token if current.work else None)
            != claimed.require_work().token
            or current.accept_operation_id is not None
        ):
            return None
        return current

    async def _commit_claimed_outcome(
        self,
        claimed: ThreadRecord,
        record: Callable[[ThreadRecord], Awaitable[None]],
    ) -> bool:
        """Retry audit append races only while this worker still owns the claim."""
        current = await self._current_claim(claimed)
        while current is not None:
            try:
                await record(current)
                return True
            except ThreadRevisionConflict:
                updated = await self._current_claim(claimed)
                if updated is None:
                    return False
                if updated.revision <= current.revision:
                    raise
                current = updated
        return False

    async def _outcome(
        self,
        claimed: ThreadRecord,
        status: Literal["queued", "failed", "needs_input"],
        reason: str,
        changes: MongoDocument,
    ) -> bool:
        item_id = uuid4().hex
        body = {"from": "running", "to": status, "reason": reason}
        update = {
            "status": status,
            "work.token": None,
            "work.last_error": reason,
            **changes,
        }

        async def record(current: ThreadRecord) -> None:
            transition_status(current.status, status)
            await self.repository.record_item(
                current.thread_id,
                scope_of(current),
                item=AuditItem(item_id=item_id, kind="status", body=body),
                expected_revision=current.revision,
                changes=update,
                required={
                    "status": "running",
                    "work.token": claimed.require_work().token,
                    "current_attempt_id": claimed.current_attempt_id,
                    "accept_operation_id": None,
                },
            )

        return await self._commit_claimed_outcome(claimed, record)

    async def recover_interrupted(self) -> int:
        """Call only while holding the singleton worker lock; never repeat generation."""
        count = 0
        after = ""
        while True:
            rows = (
                await self.repository.threads.find(
                    {
                        "_id": {"$gt": after},
                        "status": "running",
                        "work.token": {"$ne": None},
                        "work.attempt_item_id": {"$exists": True},
                    }
                )
                .sort("_id", 1)
                .limit(100)
                .to_list(100)
            )
            if not rows:
                return count
            for row in rows:
                count += int(
                    await self.fail(
                        await self.repository.decode_thread(row), "worker_interrupted"
                    )
                )
            after = rows[-1]["_id"]
