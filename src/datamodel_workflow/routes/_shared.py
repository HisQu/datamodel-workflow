from __future__ import annotations

from collections import deque
import logging
from typing import Any

from ..progress_sessions import create_progress_session, finalize_progress
from ..workflow_events import append_workflow_event, has_terminal_workflow_event


_MISSING_TERMINAL_EVENT_LOG_KEYS: set[tuple[str, str, str]] = set()
_MISSING_TERMINAL_EVENT_LOG_ORDER: deque[tuple[str, str, str]] = deque()
_MISSING_TERMINAL_EVENT_LOG_MAX = 4096


async def create_progress_session_with_start_event(
    *,
    session_id: str,
    kind: str,
    owner_user_id: str,
    step: str,
    message: str,
    logger: logging.Logger,
) -> None:
    await create_progress_session(
        session_id=session_id,
        kind=kind,
        owner_user_id=owner_user_id,
        step=step,
        percent=0.0,
    )
    try:
        await append_workflow_event(
            session_id=session_id,
            owner_user_id=owner_user_id,
            kind=kind,
            status="started",
            payload={"success": True, "message": message},
        )
    except Exception:
        logger.exception(
            "Failed to append %s start event for session '%s'.",
            kind,
            session_id,
        )


async def finalize_progress_and_emit_event(
    *,
    session_id: str,
    owner_user_id: str,
    kind: str,
    step: str,
    result_payload: dict[str, Any],
    logger: logging.Logger,
) -> None:
    await finalize_progress(
        session_id=session_id,
        owner_user_id=owner_user_id,
        step=step,
        percent=1.0,
        result=result_payload,
    )
    try:
        await append_workflow_event(
            session_id=session_id,
            owner_user_id=owner_user_id,
            kind=kind,
            status="complete" if result_payload.get("success") else "error",
            payload=result_payload,
        )
    except Exception:
        logger.exception(
            "Failed to append %s workflow event for session '%s'.",
            kind,
            session_id,
        )


def _remember_missing_terminal_event_log_key(
    key: tuple[str, str, str],
) -> bool:
    if key in _MISSING_TERMINAL_EVENT_LOG_KEYS:
        return False

    _MISSING_TERMINAL_EVENT_LOG_KEYS.add(key)
    _MISSING_TERMINAL_EVENT_LOG_ORDER.append(key)

    while len(_MISSING_TERMINAL_EVENT_LOG_ORDER) > _MISSING_TERMINAL_EVENT_LOG_MAX:
        oldest = _MISSING_TERMINAL_EVENT_LOG_ORDER.popleft()
        _MISSING_TERMINAL_EVENT_LOG_KEYS.discard(oldest)

    return True


async def warn_if_terminal_event_missing_for_completed_progress(
    *,
    session_id: str,
    owner_user_id: str,
    kind: str,
    logger: logging.Logger,
) -> None:
    try:
        has_terminal_event = await has_terminal_workflow_event(
            owner_user_id=owner_user_id,
            session_id=session_id,
            kind=kind,
        )
    except Exception:
        logger.exception(
            "Failed to verify terminal workflow event for session '%s' (kind '%s').",
            session_id,
            kind,
        )
        return

    if has_terminal_event:
        return

    log_key = (owner_user_id, session_id, kind)
    if not _remember_missing_terminal_event_log_key(log_key):
        return

    logger.warning(
        "Completed progress session '%s' (kind '%s') has no terminal workflow event. "
        "Live completion signal may have been missed; polling fallback should recover.",
        session_id,
        kind,
    )
