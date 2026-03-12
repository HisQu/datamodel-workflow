import asyncio
import json
import logging
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from ..auth import get_current_user
from ..workflow_events import AckResult, acknowledge_workflow_event, list_workflow_events

logger = logging.getLogger(__name__)


class WorkflowEventAckRequest(BaseModel):
    event_id: str


def _format_sse(*, event_id: str, event_name: str, data: dict) -> str:
    return (
        f"id: {event_id}\n"
        f"event: {event_name}\n"
        f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
    )


def create_workflow_events_router() -> APIRouter:
    router = APIRouter()

    @router.get("/api/workflow/events/stream")
    async def stream_workflow_events(
        request: Request,
        session_id: str = Query(..., min_length=1),
        kind: Optional[str] = Query(None),
        last_event_id: Optional[str] = Query(None),
        last_event_id_header: Optional[str] = Header(None, alias="Last-Event-ID"),
        current_user=Depends(get_current_user),
    ):
        owner_user_id = str(current_user["_id"])
        start_after = last_event_id or last_event_id_header

        async def event_generator():
            cursor_event_id = start_after
            poll_interval_seconds = 0.8
            heartbeat_interval_seconds = 15.0
            heartbeat_elapsed = 0.0

            while True:
                if await request.is_disconnected():
                    return

                try:
                    events = await list_workflow_events(
                        owner_user_id=owner_user_id,
                        session_id=session_id,
                        kind=kind,
                        after_event_id=cursor_event_id,
                        limit=100,
                    )
                except Exception:
                    logger.exception(
                        "Failed to read workflow events for user '%s', session '%s'.",
                        owner_user_id,
                        session_id,
                    )
                    await asyncio.sleep(1.5)
                    continue

                if events:
                    heartbeat_elapsed = 0.0
                    for event in events:
                        cursor_event_id = event["event_id"]
                        payload = {
                            "event_id": event["event_id"],
                            "session_id": event["session_id"],
                            "kind": event["kind"],
                            "status": event["status"],
                            "payload": event.get("payload", {}),
                            "created_at": event.get("created_at").isoformat()
                            if event.get("created_at")
                            else None,
                        }
                        yield _format_sse(
                            event_id=event["event_id"],
                            event_name="workflow",
                            data=payload,
                        )
                    continue

                heartbeat_elapsed += poll_interval_seconds
                if heartbeat_elapsed >= heartbeat_interval_seconds:
                    heartbeat_elapsed = 0.0
                    yield ": keep-alive\n\n"

                await asyncio.sleep(poll_interval_seconds)

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @router.post("/api/workflow/events/ack")
    async def ack_workflow_event(
        payload: WorkflowEventAckRequest,
        current_user=Depends(get_current_user),
    ):
        owner_user_id = str(current_user["_id"])
        result = await acknowledge_workflow_event(
            owner_user_id=owner_user_id,
            event_id=payload.event_id,
        )
        if result == AckResult.INVALID_ID:
            raise HTTPException(status_code=400, detail="Invalid event_id format.")
        if result == AckResult.NOT_FOUND:
            raise HTTPException(status_code=404, detail="Workflow event not found.")

        return {
            "success": True,
            "event_id": payload.event_id,
        }

    return router
