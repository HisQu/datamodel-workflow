"""A reader sends their missing items of a round's document to its lead, and the lead reruns
them in one action (the owner, 15 Dec: "They send a message to the text field, that gets staged,
the admin take that and rerun it on their connector and that shoudl feel seemless"). Module D
keeps what was sent and taken (`RoundReruns`); module C forks the Run that made the result at
its review, the lead hosting it on their own connector, and talks there with the agent.

No `from __future__ import annotations`: FastAPI reads these annotations at runtime.
"""

from fastapi import APIRouter, Response, status
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.routes.data.dependencies import DATA_WRITE_RESPONSES, Caller
from dmw.api.routes.data.reading_round_bodies import SentBody
from dmw.api.routes.data.reading_rounds import round_view
from dmw.data import RoundRerun
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId, UserId
from dmw.kernel.refs import VersionRef
from dmw.threads import AutomaticHost, TalkRequest, ThreadsModule, TurnKind, talk_review_after

round_reruns_router = APIRouter(tags=["knowledge data"])

ENTRIES_TO_THE_REVIEW = 50
"""How far after a result its review is looked for: its checks run between them."""


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RerunRequestBody(_Body):
    reader: str = Field(description="The reader whose sent items are rerun (account ID).")
    message: str = Field(
        min_length=1, description="The talk's request: the reader's items, as the lead sends them."
    )
    client_request_id: str = Field(pattern=r"^[A-Za-z0-9_.:-]{1,90}$")


class RerunBody(_Body):
    run: str
    """The fork the lead hosts: the agent annotates again there."""
    talk_sent: bool
    why: str | None = None
    """Why the fork started but the talk was not sent; nothing was undone."""


@round_reruns_router.put(
    "/knowledge-data/reading-rounds/{round_id}/documents/{item}/sent",
    summary="Send the caller's missing items in one document to the round's lead, to rerun with",
    responses=DATA_WRITE_RESPONSES,
)
async def send_items(round_id: str, item: int, caller: Caller) -> SentBody:
    await round_view(round_id, caller, Action.COMMENT, item=item)
    reader = str(caller.principal.user_id)
    staged = await caller.knowledge.round_reruns.stage(round_id, reader, item)
    return SentBody(annotator=staged.annotator, staged_at=staged.staged_at)


@round_reruns_router.delete(
    "/knowledge-data/reading-rounds/{round_id}/documents/{item}/sent",
    summary="Take sent items back while the lead has not rerun them",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=DATA_WRITE_RESPONSES,
)
async def withdraw_items(round_id: str, item: int, caller: Caller) -> Response:
    await round_view(round_id, caller, Action.COMMENT, item=item)
    reader = str(caller.principal.user_id)
    await caller.knowledge.round_reruns.withdraw(round_id, reader, item)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@round_reruns_router.post(
    "/knowledge-data/reading-rounds/{round_id}/documents/{item}/reruns",
    summary="Rerun a reader's sent items (the round's lead): fork the Run that made the result at "
    "its review, on your own connector, and send them to its agent",
    status_code=status.HTTP_201_CREATED,
    responses=DATA_WRITE_RESPONSES,
)
async def rerun_items(
    round_id: str, item: int, body: RerunRequestBody, caller: Caller
) -> RerunBody:
    by_right = (await round_view(round_id, caller, Action.PROPOSE_CHANGE)).by_right
    lead, threads = caller.principal.user_id, caller.threads
    reruns = caller.knowledge.round_reruns
    start = await reruns.start(round_id, str(lead), item, body.reader, by_right=by_right)
    source = start.source
    run = await caller.run(source.thread_id)
    after = await threads.reads.entries(
        run.thread_id, after=source.entry_number, limit=ENTRIES_TO_THE_REVIEW
    )
    review = talk_review_after(after, source.entry_number)
    if review is None:
        message = "No review that talks with the agent follows this result: it cannot rerun here."
        raise DmwError(ErrorCode.INVALID_VALUE, message)
    host = await _lead_host(threads, run.thread_id, review, lead)
    if host is None:
        message = (
            "None of your connectors is online with one route to run this on: start one, or "
            "run once yourself to choose, then rerun."
        )
        raise DmwError(ErrorCode.CONNECTOR_OFFLINE, message)
    forked = await threads.starts.fork(
        run.thread_id,
        project_id=run.project_id,
        at_entry=review,
        title=run.title,
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=lead,
        client_key=body.client_request_id,
    )
    fork = forked.thread.thread_id
    staged_at = start.staged.staged_at
    taken = RoundRerun(item=item, reader=body.reader, staged_at=staged_at, run=str(fork))
    await reruns.record(round_id, str(lead), taken, by_right=by_right)
    try:
        await threads.hosting.attach(fork, host.connector_id, lead, settings=host.settings)
        await threads.conversation.request_turn(
            fork,
            turn_kind=TurnKind.STEP,
            step_key=None,
            step=None,
            input_entries={},
            client_key=f"{body.client_request_id}-talk",
            actor=lead,
            talk=TalkRequest(review_entry=review, request=body.message, reviewed=None),
        )
    except DmwError as refused:
        return RerunBody(run=str(fork), talk_sent=False, why=refused.message)
    return RerunBody(run=str(fork), talk_sent=True)


async def _lead_host(
    threads: ThreadsModule, run: ThreadId, review: int, lead: UserId
) -> AutomaticHost | None:
    """Where the lead runs the rerun without asking, chosen as a start of the Run's Workflow would
    be, so the route runs its agent step: the Run's own route where a connector of theirs offers
    it, else their own, the routes the Run's host chose left out (the owner, 15 Dec: "rerun it on
    their connector"); `None` when they would choose. A Thread's own choice (`for_actor`) would
    keep its route at the review, where no agent step is left, so a talk could not run on it."""
    view = (await threads.starts.fork_point(run, review)).view
    if view.workflow is None:
        return None
    own = view.settings.model_copy(update={"route": None, "step_routes": {}, "fallback_routes": ()})
    for settings in (view.settings, own):
        host = await threads.automatic_hosting.for_start(
            workflow=VersionRef.parse(view.workflow),
            content_version=view.bindings.content_version,
            settings=settings,
            actor=lead,
        )
        if host is not None:
            return host
    return None
