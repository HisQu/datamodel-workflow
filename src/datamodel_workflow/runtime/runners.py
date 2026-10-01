"""Compose runner transport with the current durable thread claim."""

from __future__ import annotations

from typing import Any

from ..runners.config import RunnerPolicy
from ..runners.dispatch import ExecutionContextLike
from ..runners.service import RunnerService


def build_runner_service(database: Any, *, policy: RunnerPolicy) -> RunnerService:
    async def claim_is_current(context: ExecutionContextLike) -> bool:
        current = await database["threads"].find_one(
            {
                "_id": context.thread_id,
                "owner_id": context.owner_id,
                "status": "running",
                "current_attempt_id": context.attempt_id,
                "work.token": context.claim_token,
            },
            {"_id": 1},
        )
        return current is not None

    return RunnerService(database, policy=policy, claim_is_current=claim_is_current)
