from __future__ import annotations

import asyncio
from typing import Awaitable, Callable, Iterable


TRANSIENT_THREAD_LOGGING_MESSAGE_MARKERS = (
    "connection pool paused",
    "autoreconnect",
    "networktimeout",
    "serverselectiontimeout",
    "timed out",
    "temporarily unavailable",
)


def is_transient_thread_logging_message(message: str) -> bool:
    lowered = message.lower()
    return any(marker in lowered for marker in TRANSIENT_THREAD_LOGGING_MESSAGE_MARKERS)


async def resilient_add_message_to_thread(
    *,
    original_add_message: Callable[..., Awaitable[dict]],
    thread_id,
    message,
    user_id,
    agent,
    transient_errors: Iterable[type[BaseException]] = (),
    logger,
    max_attempts: int = 3,
    base_delay_seconds: float = 0.2,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> dict:
    last_result = None
    transient_errors_tuple = tuple(transient_errors)

    for attempt in range(1, max_attempts + 1):
        try:
            result = await original_add_message(
                thread_id=thread_id,
                message=message,
                user_id=user_id,
                agent=agent,
            )
        except Exception as exc:
            error_message = str(exc)
            is_transient_mongo_error = isinstance(exc, transient_errors_tuple) or (
                is_transient_thread_logging_message(error_message)
            )

            if not is_transient_mongo_error:
                raise

            if attempt < max_attempts:
                delay = base_delay_seconds * attempt
                logger.warning(
                    "Transient OPA thread logging exception in thread '%s' (agent=%s), retry %s/%s in %.1fs: %s",
                    thread_id,
                    agent,
                    attempt,
                    max_attempts,
                    delay,
                    error_message,
                )
                await sleep(delay)
                continue

            logger.warning(
                "Non-fatal OPA thread logging exception ignored for thread '%s' (agent=%s) after %s attempts: %s",
                thread_id,
                agent,
                max_attempts,
                error_message,
            )
            return {
                "status": "ok",
                "message": "Thread logging temporarily unavailable.",
            }

        last_result = result

        if not (isinstance(result, dict) and result.get("status") == "error"):
            return result

        error_message = str(result.get("message", ""))
        if not error_message.startswith("Error adding message to thread"):
            return result
        if not is_transient_thread_logging_message(error_message):
            logger.error(
                "OPA thread logging returned non-transient error for thread '%s' (agent=%s): %s",
                thread_id,
                agent,
                error_message,
            )
            return result

        if attempt < max_attempts:
            delay = base_delay_seconds * attempt
            logger.warning(
                "Transient OPA thread logging failure in thread '%s' (agent=%s), retry %s/%s in %.1fs: %s",
                thread_id,
                agent,
                attempt,
                max_attempts,
                delay,
                error_message,
            )
            await sleep(delay)
            continue

        logger.warning(
            "Non-fatal OPA thread logging failure ignored for thread '%s' (agent=%s) after %s attempts: %s",
            thread_id,
            agent,
            max_attempts,
            error_message,
        )
        return {"status": "ok", "message": "Thread logging temporarily unavailable."}

    return last_result
