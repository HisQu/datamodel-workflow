from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Optional

from pymongo.errors import PyMongoError


def now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def expires_at(ttl_seconds: int, now: Optional[datetime] = None) -> datetime:
    base = now or now_utc()
    return base + timedelta(seconds=ttl_seconds)


async def run_with_retry(
    operation_name: str,
    operation,
    *,
    logger,
    retries: int = 3,
    initial_delay_seconds: float = 0.2,
    raise_on_failure: bool = True,
):
    delay = initial_delay_seconds
    last_error: Optional[Exception] = None

    for attempt in range(1, retries + 1):
        try:
            return await operation()
        except PyMongoError as exc:
            last_error = exc
            if attempt >= retries:
                break
            await asyncio.sleep(delay)
            delay = min(delay * 2.0, 1.5)

    if raise_on_failure and last_error is not None:
        raise last_error

    if last_error is not None:
        logger.warning(
            "Mongo operation '%s' failed after %s attempts: %s",
            operation_name,
            retries,
            last_error,
        )
    return None
