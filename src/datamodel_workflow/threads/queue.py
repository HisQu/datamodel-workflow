"""Durable scheduling on the thread document, using the existing audited CAS writes."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Literal, cast
from uuid import uuid4

from pydantic import Field

from .models import Attempt, Draft, FrozenModel, ThreadScope, transition_status
from .repository import MongoDocument, ThreadConflict, ThreadRepository


class WorkerPolicy(FrozenModel):
    concurrency: int = Field(default=4, ge=1, le=32)
    interactive_burst: int = Field(default=4, ge=1, le=100)
    poll_seconds: float = Field(default=0.5, gt=0, le=30)
    run_timeout_seconds: float = Field(default=300.0, gt=0, le=3600)
    rate_limit_delay_seconds: float = Field(default=30.0, gt=0, le=3600)
    rate_limit_deadline_seconds: float = Field(default=600.0, gt=0, le=86400)
    max_rate_limit_deferrals: int = Field(default=3, ge=0, le=20)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def scope_of(thread: MongoDocument) -> ThreadScope:
    return ThreadScope(project_id=thread["project_id"], owner_id=thread["owner_id"])


def queued_work(prepared: MongoDocument, policy: WorkerPolicy, at: datetime,
                *, ready: bool = True) -> MongoDocument:
    return {
        "prepared": prepared,
        "not_before": at,
        "deadline": at + timedelta(seconds=policy.rate_limit_deadline_seconds),
        "deferrals": 0,
        "token": None,
        "ready": ready,
    }


class ThreadQueue:
    """No second job collection: state, prepared input and attempt token move together."""

    def __init__(self, repository: ThreadRepository) -> None:
        self.repository = repository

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
        prepared: MongoDocument,
        expected_revision: int,
        *,
        policy: WorkerPolicy,
        at: datetime | None = None,
        ready: bool = True,
    ) -> None:
        at = at or now_utc()
        # One append reserves both the immutable attempt and its executable input.
        await self.repository.add_attempt(
            thread_id,
            scope,
            attempt,
            expected_revision,
            work=queued_work(prepared, policy, at, ready=ready),
        )

    async def claim(
        self,
        *,
        prefer_batch: bool = False,
        at: datetime | None = None,
    ) -> MongoDocument | None:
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
                        "work.prepared": {"$exists": True},
                        "work.ready": True,
                        "accept_operation_id": None,
                    },
                    sort=[("work.not_before", 1), ("created_at", 1), ("_id", 1)],
                )
                if candidate is not None:
                    break
            if candidate is None:
                return None
            scope = scope_of(candidate)
            token = uuid4().hex
            try:
                await self.repository._record(
                    candidate["_id"],
                    scope,
                    item_id=token,
                    kind="status",
                    body={"from": "queued", "to": "running", "attempt_token": token},
                    expected_revision=candidate["revision"],
                    changes={"status": "running", "work.token": token},
                    required={
                        "status": "queued",
                        "current_attempt_id": candidate["current_attempt_id"],
                        "accept_operation_id": None,
                    },
                )
                return await self.repository.get(candidate["_id"], scope)
            except ThreadConflict:
                continue
        return None

    async def finish(
        self,
        claimed: MongoDocument,
        content: MongoDocument,
        *,
        valid: bool,
    ) -> bool:
        current = await self._current_claim(claimed)
        if current is None:
            return False
        try:
            await self.repository.add_draft(
                current["_id"],
                scope_of(current),
                Draft(
                    attempt_id=current["current_attempt_id"],
                    revision=1,
                    content=content,
                ),
                current["revision"],
                item_id=f"{current['work']['token']}:draft",
                completion_token=current["work"]["token"],
                completion_status="needs_review" if valid else "needs_input",
            )
            return True
        except ThreadConflict:
            return False

    async def fail(self, claimed: MongoDocument, reason: str) -> bool:
        return await self._outcome(claimed, "failed", reason, {})

    async def needs_input(self, claimed: MongoDocument, reason: str) -> bool:
        return await self._outcome(claimed, "needs_input", reason, {})

    async def defer(
        self,
        claimed: MongoDocument,
        *,
        policy: WorkerPolicy,
        retry_after: float | None,
        at: datetime | None = None,
    ) -> bool:
        current = await self._current_claim(claimed)
        if current is None:
            return False
        at = at or now_utc()
        work = current["work"]
        due = at + timedelta(
            seconds=max(policy.rate_limit_delay_seconds, retry_after or 0)
        )
        deadline = work["deadline"].replace(tzinfo=timezone.utc)
        if work["deferrals"] >= policy.max_rate_limit_deferrals or due > deadline:
            return await self.fail(claimed, "rate_limit_budget_exhausted")
        return await self._outcome(
            claimed,
            "queued",
            "rate_limited",
            {
                "work.not_before": due,
                "work.deferrals": work["deferrals"] + 1,
            },
        )

    async def _current_claim(self, claimed: MongoDocument) -> MongoDocument | None:
        current = await self.repository.get(claimed["_id"], scope_of(claimed))
        if (
            current["status"] != "running"
            or current.get("current_attempt_id") != claimed["current_attempt_id"]
            or current.get("work", {}).get("token") != claimed["work"]["token"]
        ):
            return None
        return current

    async def _outcome(
        self,
        claimed: MongoDocument,
        status: Literal["queued", "failed", "needs_input"],
        reason: str,
        changes: MongoDocument,
    ) -> bool:
        current = await self._current_claim(claimed)
        if current is None:
            return False
        transition_status(current["status"], status)
        try:
            await self.repository._record(
                current["_id"],
                scope_of(current),
                item_id=uuid4().hex,
                kind="status",
                body={"from": "running", "to": status, "reason": reason},
                expected_revision=current["revision"],
                changes={
                    "status": status,
                    "work.token": None,
                    "work.last_error": reason,
                    **changes,
                },
                required={
                    "status": "running",
                    "work.token": claimed["work"]["token"],
                    "accept_operation_id": None,
                },
            )
            return True
        except ThreadConflict:
            return False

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
                        "work.prepared": {"$exists": True},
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
                    await self.fail(cast(dict[str, Any], row), "worker_interrupted")
                )
            after = rows[-1]["_id"]
