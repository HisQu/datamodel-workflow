from __future__ import annotations

import logging
from typing import Any

from ..progress_sessions import create_progress_session, finalize_progress
from ..workflow_events import append_workflow_event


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
