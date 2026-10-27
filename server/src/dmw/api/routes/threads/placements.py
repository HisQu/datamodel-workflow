"""HTTP routes of settling and snoozing Threads in the caller's own list (F44).

Anyone who may read a Thread's project may place it in their list; the placement is theirs
alone. No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from datetime import datetime
from typing import Self

from fastapi import APIRouter
from pydantic import AwareDatetime, BaseModel, ConfigDict

from dmw.accounts import Action
from dmw.api.routes.threads.dependencies import THREAD_RESPONSES, THREAD_WRITE_RESPONSES, Caller
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId
from dmw.threads import PERSON_PLACEMENT_EVENTS, PlacementEvent, PlacementState, ThreadPlacement

placements_router = APIRouter(tags=["threads"])


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class PlaceThreadBody(_Body):
    event: PlacementEvent
    snoozed_until: AwareDatetime | None = None
    """For `snooze` only: when the Thread wakes."""
    pin_order_key: str | None = None
    """For `pin` only, when dragged into place: where it sorts among the pins."""


class ThreadPlacementBody(_Body):
    thread_id: str
    state: PlacementState
    pinned_at: datetime | None
    """While pinned: the person's Pinned section holds it (unless snoozed)."""
    pin_order_key: str | None
    """While pinned and dragged into place: the Pinned section sorts by it."""
    settled_at: datetime | None
    snoozed_at: datetime | None
    """When the snooze began: a person's input asked for after it wakes the Thread early."""
    snoozed_until: datetime | None
    woke_at: datetime | None
    """When the Thread woke the snooze (work started, or a person step asked for), while `woke`."""
    returned_at: datetime | None
    """When the person last brought it back to the active list; the active order counts it."""

    @classmethod
    def of(cls, placement: ThreadPlacement) -> Self:
        return cls(
            thread_id=str(placement.thread_id),
            state=placement.state,
            pinned_at=placement.pinned_at,
            pin_order_key=placement.pin_order_key,
            settled_at=placement.settled_at,
            snoozed_at=placement.snoozed_at,
            snoozed_until=placement.snoozed_until,
            woke_at=placement.woke_at,
            returned_at=placement.returned_at,
        )


@placements_router.get(
    "/projects/{project_id}/thread-placements",
    summary="The Threads you settled or snoozed in this project; the others are active",
    responses=THREAD_RESPONSES,
)
async def list_thread_placements(project_id: str, caller: Caller) -> list[ThreadPlacementBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    placements = await caller.threads.placements.of_project(caller.principal.user_id, project)
    return [ThreadPlacementBody.of(placement) for placement in placements]


@placements_router.post(
    "/threads/{thread_id}/placement",
    summary="Settle, un-settle, snooze or wake a Thread in your own list",
    responses=THREAD_WRITE_RESPONSES,
)
async def place_thread(
    thread_id: str, body: PlaceThreadBody, caller: Caller
) -> ThreadPlacementBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    if body.event not in PERSON_PLACEMENT_EVENTS:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Settle, un-settle, snooze or wake; the Thread itself wakes a snooze early.",
            details={"field": "event"},
        )
    placement = await caller.threads.placements.place(
        caller.principal.user_id,
        thread,
        body.event,
        snoozed_until=body.snoozed_until,
        pin_order_key=body.pin_order_key,
    )
    return ThreadPlacementBody.of(placement)
