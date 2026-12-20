"""HTTP routes of settling and snoozing Threads in the caller's own list (F44).

Anyone who may read a Thread's project may place it in their list; the placement is theirs
alone. Settle is module C's one command (`RunSettling`) on both routes: it ends a Run waiting
for its host's input where their preference says so, and says what it did. No
`from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Final, Self

from fastapi import APIRouter, Depends, Request, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from dmw.accounts import Action, SettleWaiting
from dmw.api.request_ids import request_id_of
from dmw.api.routes.content.dependencies import Caller as ContentCallerDependency
from dmw.api.routes.content.dependencies import ContentCaller
from dmw.api.routes.content.reviews.persons_inbox import persons_inbox
from dmw.api.routes.data.dependencies import Caller as DataCallerDependency
from dmw.api.routes.data.dependencies import DataCaller
from dmw.api.routes.threads.dependencies import (
    THREAD_RESPONSES,
    THREAD_WRITE_RESPONSES,
    Caller,
    ThreadCaller,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId
from dmw.kernel.problem_details import ProblemDetails, problem_details_for
from dmw.threads import (
    PERSON_PLACEMENT_EVENTS,
    PlacementEvent,
    PlacementState,
    ThreadPlacement,
    ThreadRecord,
)
from dmw.threads.public.viewer_waits import SettleOutcome

placements_router = APIRouter(tags=["threads"])


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class PlaceThreadBody(_Body):
    event: PlacementEvent
    snoozed_until: AwareDatetime | None = None
    """For `snooze` only: when the Thread wakes."""


class PinOrderBody(_Body):
    thread_ids: list[str]
    """Your pinned Threads in the project, in their new order. One no longer pinned is
    skipped; pins left out keep their place."""


class ThreadPlacementBody(_Body):
    thread_id: str
    state: PlacementState
    pinned_at: datetime | None
    """While pinned: the person's Pinned section holds it (unless snoozed)."""
    pin_rank: int | None
    """In the list, while pinned and in your pin order: its place there, from 0. The answer to
    a single placement leaves it empty; the list reads it again."""
    settled_at: datetime | None
    snoozed_at: datetime | None
    """When the snooze began: a person's input asked for after it wakes the Thread early."""
    snoozed_until: datetime | None
    woke_at: datetime | None
    """When the Thread woke the snooze (work started, or a person step asked for), while `woke`."""
    returned_at: datetime | None
    """When the person last brought it back to the active list; the active order counts it."""

    @classmethod
    def of(cls, placement: ThreadPlacement, *, pin_rank: int | None = None) -> Self:
        return cls(
            thread_id=str(placement.thread_id),
            state=placement.state,
            pinned_at=placement.pinned_at,
            pin_rank=pin_rank,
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
    return [
        ThreadPlacementBody.of(listed.placement, pin_rank=listed.pin_rank) for listed in placements
    ]


MAXIMUM_SETTLED_AT_ONCE: Final = 200
"""How many Runs one Settle may name."""


class SettleRunsBody(_Body):
    thread_ids: list[str] = Field(min_length=1, max_length=MAXIMUM_SETTLED_AT_ONCE)
    """Your Runs in the project to settle, each in turn, past any that is refused."""


class SettledRunBody(_Body):
    thread_id: str
    outcome: SettleOutcome
    placement: ThreadPlacementBody | None
    """As written; `None` when refused."""
    problem: ProblemDetails | None
    """Why its end or its Settle was refused, with `end_refused` or `refused`."""


@dataclass(frozen=True, slots=True)
class _Settled:
    body: SettledRunBody
    refusal: DmwError | None = None
    """The Settle's own refusal, for the single route to raise."""


@dataclass(frozen=True, slots=True)
class _Settler:
    """Module C's one Settle, with what waits for the caller (modules B and D) and their
    `settle_waiting` preference (module A)."""

    caller: ThreadCaller
    content: ContentCaller
    data: DataCaller
    request: Request

    async def settle(self, project: ProjectId, thread_ids: Sequence[str]) -> list[_Settled]:
        """Each Run in turn, with what waits for the caller read once; a refused one is said
        in its line, and the rest are still settled."""
        caller = self.caller
        inbox = await persons_inbox(self.content, self.data, caller.threads, project)
        preferences = await caller.accounts.preferences.read(caller.principal)
        ends_waiting = preferences.settle_waiting is SettleWaiting.END
        results: list[_Settled] = []
        for thread_id in thread_ids:
            try:
                thread = _in_project(
                    await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT), project
                )
                done = await caller.threads.settling.settle(
                    caller.principal.user_id,
                    thread,
                    waiting=inbox.waiting,
                    ends_waiting=ends_waiting,
                )
            except DmwError as refused:
                body = SettledRunBody(
                    thread_id=thread_id,
                    outcome=SettleOutcome.REFUSED,
                    placement=None,
                    problem=self._problem(refused),
                )
                results.append(_Settled(body=body, refusal=refused))
                continue
            refusal = done.end_refusal
            body = SettledRunBody(
                thread_id=thread_id,
                outcome=done.outcome,
                placement=ThreadPlacementBody.of(done.placement),
                problem=self._problem(refusal) if refusal is not None else None,
            )
            results.append(_Settled(body=body))
        return results

    def _problem(self, error: DmwError) -> ProblemDetails:
        request = self.request
        return problem_details_for(
            error, request_id=request_id_of(request), instance=request.url.path
        )


def _in_project(thread: ThreadRecord, project: ProjectId) -> ThreadRecord:
    if thread.project_id != project:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "This Run is in another project.",
            details={"field": "thread_ids", "thread_id": str(thread.thread_id)},
        )
    return thread


def _settler(
    caller: Caller,
    content: ContentCallerDependency,
    data: DataCallerDependency,
    request: Request,
) -> _Settler:
    return _Settler(caller=caller, content=content, data=data, request=request)


Settler = Annotated[_Settler, Depends(_settler)]


@placements_router.post(
    "/threads/{thread_id}/placement",
    summary="Settle, un-settle, snooze or wake a Thread in your own list",
    responses=THREAD_WRITE_RESPONSES,
)
async def place_thread(
    thread_id: str, body: PlaceThreadBody, caller: Caller, settler: Settler
) -> ThreadPlacementBody:
    """Settle here is the one Settle (`settle_runs`), which says there what it ended or failed
    to end; here a refused Settle is the error."""
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    if body.event not in PERSON_PLACEMENT_EVENTS:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Settle, un-settle, snooze or wake; the Thread itself wakes a snooze early.",
            details={"field": "event"},
        )
    if body.event is PlacementEvent.SETTLE:
        (settled,) = await settler.settle(thread.project_id, [thread_id])
        if settled.refusal is not None:
            raise settled.refusal
        if settled.body.placement is None:  # pragma: no cover - settled when not refused
            raise AssertionError(thread_id)
        return settled.body.placement
    placement = await caller.threads.placements.place(
        caller.principal.user_id,
        thread,
        body.event,
        snoozed_until=body.snoozed_until,
    )
    return ThreadPlacementBody.of(placement)


@placements_router.post(
    "/projects/{project_id}/threads/settle",
    summary="Settle your Runs, ending each that waits for your input where you chose so",
    responses=THREAD_WRITE_RESPONSES,
)
async def settle_runs(
    project_id: str, body: SettleRunsBody, settler: Settler
) -> list[SettledRunBody]:
    project = ProjectId.parse(project_id)
    await settler.caller.require(Action.READ_PROJECT, project)
    return [item.body for item in await settler.settle(project, body.thread_ids)]


@placements_router.put(
    "/projects/{project_id}/thread-placements/pin-order",
    summary="Put your pinned Threads in this project in a new order",
    status_code=204,
    responses=THREAD_WRITE_RESPONSES,
)
async def order_pinned_threads(project_id: str, body: PinOrderBody, caller: Caller) -> Response:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    order = [ThreadId.parse(thread_id) for thread_id in body.thread_ids]
    await caller.threads.placements.order_pins(caller.principal.user_id, project, order)
    return Response(status_code=204)
