"""HTTP routes of settling and snoozing Threads in the caller's own list (F44).

Anyone who may read a Thread's project may place it in their list; the placement is theirs
alone. Settle is module C's one command (`RunSettling`) on both routes: it ends a Run waiting
for its host's input where their preference says so, and says what it did. No
`from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from collections.abc import Sequence
from datetime import datetime
from typing import Final, Self

from fastapi import APIRouter, Request, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from dmw.accounts import Action, SettleWaiting
from dmw.api.composition.persons_inbox import persons_inbox
from dmw.api.request_ids import request_id_of
from dmw.api.resources import application_resources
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
    thread_not_found,
)
from dmw.threads.public.viewer_waits import Settled, SettleOutcome, waits_for_input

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
    settle_outcome: SettleOutcome | None = None
    """For a `settle` only: what the one Settle did (`settled`, `ended` or `end_refused`)."""
    end_problem: ProblemDetails | None = None
    """With `end_refused`: why the end was refused; the Run is settled and waits on."""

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
    summary="The Threads you settled or snoozed in this project, of those you read; the others "
    "are active",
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
    may_end: bool = True
    """You were told this Settle may end them. `false`: each is only settled, so a Run your
    list did not yet show waiting for you is never ended unseen (review round 2, F2)."""


class SettledRunBody(_Body):
    thread_id: str
    outcome: SettleOutcome
    problem: ProblemDetails | None
    """Why its end or its Settle was refused, with `end_refused` or `refused`."""


async def _settle(
    caller: ThreadCaller,
    request: Request,
    project: ProjectId,
    thread_ids: Sequence[str],
    *,
    may_end: bool,
) -> list[tuple[str, Settled | DmwError]]:
    """Module C's one Settle for each Run in turn, past any refused, with the caller's
    `settle_waiting` preference and, where it may end a Run, what waits for them
    (`persons_inbox`, read once). `may_end`: the person was told this Settle may end them."""
    person = caller.principal.user_id
    preferences = await caller.accounts.preferences.read(caller.principal)
    ends_waiting = may_end and preferences.settle_waiting is SettleWaiting.END
    waiting = (
        (await persons_inbox(application_resources(request), caller.principal, project)).waiting
        if ends_waiting
        else frozenset()
    )
    results: list[tuple[str, Settled | DmwError]] = []
    for thread_id in thread_ids:
        try:
            thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
            listing = await caller.threads.reads.listing(thread.thread_id)
            if thread.project_id != project or listing is None:
                raise thread_not_found(thread.thread_id)
            waits = waits_for_input(
                listing.projection,
                waits_for_viewer=thread.thread_id in waiting,
                host=listing.host,
                viewer=str(person),
                can_settle=listing.can_settle,
            )
            settled = await caller.threads.settling.settle(
                person,
                thread,
                waits_for_input=waits,
                ends_waiting=ends_waiting,
                read_through=listing.last_entry_number,
            )
        except DmwError as refused:
            results.append((thread_id, refused))
            continue
        results.append((thread_id, settled))
    return results


def _problem(request: Request, error: DmwError | None) -> ProblemDetails | None:
    if error is None:
        return None
    return problem_details_for(error, request_id=request_id_of(request), instance=request.url.path)


@placements_router.post(
    "/threads/{thread_id}/placement",
    summary="Settle, hide, bring back, snooze, wake or pin a Thread in your own list",
    responses=THREAD_WRITE_RESPONSES,
)
async def place_thread(
    thread_id: str, body: PlaceThreadBody, caller: Caller, request: Request
) -> ThreadPlacementBody:
    """Settle here is the one Settle (`settle_runs`); its answer says what it did, and a
    refused Settle is the error. Someone else's Run is hidden instead (`hide`), which never ends
    it; `unsettle` brings either back."""
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    if body.event not in PERSON_PLACEMENT_EVENTS:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Settle, hide, un-settle, snooze or wake; the Thread itself wakes a snooze early.",
            details={"field": "event"},
        )
    if body.event is PlacementEvent.SETTLE:
        ((_, settled),) = await _settle(
            caller, request, thread.project_id, [thread_id], may_end=True
        )
        if isinstance(settled, DmwError):
            raise settled
        return ThreadPlacementBody.of(settled.placement).model_copy(
            update={
                "settle_outcome": settled.outcome,
                "end_problem": _problem(request, settled.end_refusal),
            }
        )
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
    project_id: str, body: SettleRunsBody, caller: Caller, request: Request
) -> list[SettledRunBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    return [
        SettledRunBody(
            thread_id=thread_id, outcome=SettleOutcome.REFUSED, problem=_problem(request, done)
        )
        if isinstance(done, DmwError)
        else SettledRunBody(
            thread_id=thread_id, outcome=done.outcome, problem=_problem(request, done.end_refusal)
        )
        for thread_id, done in await _settle(
            caller, request, project, body.thread_ids, may_end=body.may_end
        )
    ]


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
