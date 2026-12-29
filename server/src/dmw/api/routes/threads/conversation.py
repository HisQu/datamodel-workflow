"""HTTP routes of Threads: start, list, read, page, search, fork, and writing in a Thread
(threads.md, Provided interface). Every write carries the client's idempotency key and
answers with problem details. No `from __future__ import annotations`: FastAPI reads route
annotations at runtime.
"""

from http import HTTPStatus
from typing import Annotated, Final

from fastapi import APIRouter, Query

from dmw.accounts import Action
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.content.dependencies import RequestLanguage
from dmw.api.routes.content.project_content.process_contracts import PreparedWorkflowBody
from dmw.api.routes.threads.bodies import (
    EntriesPageBody,
    HumanInputBody,
    PostMessageBody,
    RequestTurnBody,
    RunCountBody,
    SearchHitBody,
    StartPreparationBody,
    StartThreadBody,
    StepPlansBody,
    TalkBody,
    ThreadBody,
    ThreadStepPlanBody,
    TurnBody,
    overview_body,
)
from dmw.api.routes.threads.dependencies import (
    THREAD_RESPONSES,
    THREAD_WRITE_CONFLICTS,
    THREAD_WRITE_RESPONSES,
    Caller,
)
from dmw.api.routes.threads.fork_bodies import (
    ForkBody,
    ForkPointBody,
    ForkPreviewBody,
    ForkRequestBody,
)
from dmw.api.routes.threads.prompt_part_bodies import PromptPartsBody, PromptPartsRequestBody
from dmw.api.routes.threads.tool_approval_bodies import (
    ToolApprovalAnswerBody,
    ToolApprovalAnsweredBody,
)
from dmw.api.routes.threads.workflow_choice import start_action
from dmw.api.threads_people import run_actions
from dmw.kernel.ids import ItemId, ProjectId, ThreadId, TurnId
from dmw.kernel.refs import VersionRef
from dmw.threads import ThreadEntry, ThreadListing, TurnKind, fork_refusal

DEFAULT_PAGE: Final = 100
FOLLOWING: Final = (
    "A Workflow's item ID: only the Runs that follow it now, at any of its versions (#192)."
)
_HUMAN_INPUT_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **THREAD_WRITE_RESPONSES,
    409: problem_response_documentation(
        f"{THREAD_WRITE_CONFLICTS}. A release's `where` answer that sends it to ResearchSpace: "
        "`researchspace_not_configured`, or `researchspace_not_enabled` (the project rule "
        "`publish_to_researchspace` is off)."
    ),
}

threads_router = APIRouter(tags=["threads"])


@threads_router.post(
    "/projects/{project_id}/threads",
    summary="Start a Thread, free or from a Workflow version",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def start_thread(project_id: str, body: StartThreadBody, caller: Caller) -> ThreadBody:
    project = ProjectId.parse(project_id)
    workflow = VersionRef.parse(body.workflow) if body.workflow is not None else None
    await caller.require(await start_action(caller, project, workflow), project)
    loaded = await caller.threads.starts.start(
        project_id=project,
        title=body.title,
        workflow=workflow,
        bindings=body.bindings,
        settings=body.settings,
        actor=caller.principal.user_id,
        client_key=body.client_request_id,
        input_values=body.input_values,
        routes=body.routes,
    )
    return await overview_body(caller, loaded.thread.thread_id)


@threads_router.post(
    "/projects/{project_id}/threads/start-preparation",
    summary="What a start on these bindings with these values gives the Workflow and each "
    "of its steps: the start form, each step's plan and what the start asks for; writes "
    "nothing",
    responses=THREAD_RESPONSES,
)
async def prepare_start(
    project_id: str, body: StartPreparationBody, caller: Caller, language: RequestLanguage
) -> PreparedWorkflowBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    prepared = await caller.threads.starts.prepare_start(
        project,
        VersionRef.parse(body.workflow),
        body.bindings,
        body.input_values,
        reader=caller.principal.user_id,
    )
    return PreparedWorkflowBody.of(prepared, language)


@threads_router.get(
    "/projects/{project_id}/threads",
    summary="A project's Threads, most recently active first, with each one's status",
    responses=THREAD_RESPONSES,
)
async def list_threads(
    project_id: str,
    caller: Caller,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE,
    workflow: Annotated[str | None, Query(description=FOLLOWING)] = None,
) -> list[ThreadListing]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    following = None if workflow is None else ItemId.parse(workflow)
    return await caller.threads.reads.list_threads(
        project, reader=caller.principal.user_id, limit=limit, following=following
    )


@threads_router.get(
    "/projects/{project_id}/threads/count",
    summary="How many of a project's Runs follow one Workflow now, whatever a page holds",
    responses=THREAD_RESPONSES,
)
async def count_runs(
    project_id: str, caller: Caller, workflow: Annotated[str, Query(description=FOLLOWING)]
) -> RunCountBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    return RunCountBody(
        count=await caller.threads.reads.count_following(
            project, ItemId.parse(workflow), reader=caller.principal.user_id
        )
    )


@threads_router.get(
    "/threads/{thread_id}",
    summary="A Thread: state, host, settings, bindings, Workflow progress, open turn",
    responses=THREAD_RESPONSES,
)
async def read_thread(thread_id: str, caller: Caller) -> ThreadBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    return await overview_body(caller, thread.thread_id)


@threads_router.get(
    "/threads/{thread_id}/entries",
    summary="A page of the Thread's path after an entry number",
    responses=THREAD_RESPONSES,
)
async def read_entries(
    thread_id: str,
    caller: Caller,
    after: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE,
) -> EntriesPageBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    entries = await caller.threads.reads.entries(thread.thread_id, after=after, limit=limit)
    overview = await caller.threads.reads.overview(thread.thread_id)
    return EntriesPageBody(
        thread_id=str(thread.thread_id),
        entries=entries,
        last_entry_number=overview.loaded.view.last_number,
    )


@threads_router.post(
    "/threads/{thread_id}/step-plans",
    summary="Each step of the Thread's Workflow with what has run, and a run's values for one "
    "step if given: where each input's value comes from, which steps it waits for, and what "
    "it asks for on their behalf; writes nothing",
    responses=THREAD_RESPONSES,
)
async def read_step_plans(
    thread_id: str, body: StepPlansBody, caller: Caller, language: RequestLanguage
) -> list[ThreadStepPlanBody]:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    plans = await caller.threads.reads.step_plans(
        thread.thread_id, step_key=body.step_key, values=body.input_values
    )
    return [ThreadStepPlanBody.of_thread(plan, language) for plan in plans]


@threads_router.post(
    "/threads/{thread_id}/prompt-parts",
    summary="Each part an agent step's prompt fills itself, and the prompt, as its run would "
    "fill them now, with a run's values for it if given (F148); writes nothing",
    responses=THREAD_RESPONSES,
)
async def read_prompt_parts(
    thread_id: str, body: PromptPartsRequestBody, caller: Caller
) -> PromptPartsBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    filled = await caller.threads.reads.prompt_parts(
        thread.thread_id,
        body.step_key,
        reader=caller.principal.user_id,
        values=body.input_values,
    )
    return PromptPartsBody.of(filled)


@threads_router.get(
    "/threads/{thread_id}/fork-point",
    summary="The bindings and Workflow at an entry, which a fork there inherits",
    responses=THREAD_RESPONSES,
)
async def read_fork_point(
    thread_id: str, caller: Caller, at_entry: Annotated[int, Query(ge=1)]
) -> ForkPointBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    point = await caller.threads.starts.fork_point(thread.thread_id, at_entry)
    return ForkPointBody(
        at_entry=at_entry, bindings=point.view.bindings, workflow=point.view.workflow
    )


@threads_router.get(
    "/threads/{thread_id}/forks",
    summary="The Threads forked from this one",
    responses=THREAD_RESPONSES,
)
async def list_forks(thread_id: str, caller: Caller) -> list[ThreadListing]:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    return await caller.threads.reads.forks_of(thread.thread_id, reader=caller.principal.user_id)


@threads_router.get(
    "/search/threads",
    summary="Search Thread entries and titles in the projects you may read",
    responses=THREAD_RESPONSES,
)
async def search_threads(
    caller: Caller,
    query: Annotated[str, Query(min_length=1, max_length=480)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[SearchHitBody]:
    projects = await caller.accounts.projects.list_readable(caller.principal)
    readable = [project.id for project in projects]
    reads = caller.threads.reads
    runs = await reads.visibility.scope(caller.principal.user_id, readable)
    hits = await reads.search(runs, query, limit=limit)
    return [SearchHitBody.of(hit) for hit in hits]


@threads_router.post(
    "/threads/{thread_id}/fork",
    summary="Fork the Thread at an entry: a new Thread you host, saved until you attach",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def fork_thread(thread_id: str, body: ForkBody, caller: Caller) -> ThreadBody:
    # The fork's start admits it by the one fork rule (`fork_refusal`), as its preview decides.
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    request = body.request()
    loaded = await caller.threads.starts.fork(
        thread.thread_id,
        project_id=thread.project_id,
        at_entry=request.at_entry,
        title=body.title,
        bindings=request.bindings,
        workflow=request.workflow,
        continue_with_step=request.continue_with_step,
        actor=caller.principal.user_id,
        client_key=body.client_request_id,
        corpus_version=request.corpus_version,
    )
    return await overview_body(caller, loaded.thread.thread_id)


@threads_router.post(
    "/threads/{thread_id}/fork-preview",
    summary="What a fork would keep and run, from the fork's own plan, and whether the caller "
    "may make it: refused for the first permission the fork or its Workflow's steps need that "
    "they lack, with what would open it, as the fork route decides; writes nothing",
    responses=THREAD_RESPONSES,
)
async def preview_fork(thread_id: str, body: ForkRequestBody, caller: Caller) -> ForkPreviewBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    preview = await caller.threads.starts.preview_fork(
        thread.project_id, thread.thread_id, body.request(), caller.principal.user_id
    )
    outline = preview.plan.outline
    needs = run_actions(() if outline is None else outline.needs)
    refused = fork_refusal(
        await caller.refused(thread.project_id, (Action.PROPOSE_CHANGE,)),
        await caller.refused(thread.project_id, needs),
    )
    return ForkPreviewBody.of(preview, refused)


@threads_router.post(
    "/threads/{thread_id}/messages",
    summary="Post a message; the agent answers when the policy says so",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def post_message(thread_id: str, body: PostMessageBody, caller: Caller) -> ThreadEntry:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.COMMENT)
    return await caller.threads.conversation.append_message(
        thread.thread_id,
        text=body.text,
        mentions=body.mentions,
        client_key=body.client_message_id,
        actor=caller.principal.user_id,
    )


@threads_router.post(
    "/threads/{thread_id}/turns",
    summary=("Run now: a reply, a step by key, a rerun, a step version ad hoc, or a tool version"),
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def request_turn(thread_id: str, body: RequestTurnBody, caller: Caller) -> ThreadEntry:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.COMMENT)
    return await caller.threads.conversation.request_turn(
        thread.thread_id,
        turn_kind=body.kind,
        step_key=body.step_key,
        step=VersionRef.parse(body.step) if body.step is not None else None,
        input_entries=body.input_entries,
        input_values=body.input_values,
        client_key=body.client_request_id,
        actor=caller.principal.user_id,
        agent_setup=body.agent_setup,
        tool=VersionRef.parse(body.tool) if body.tool is not None else None,
        parameters=body.parameters,
        retries_reply=body.retries_reply,
    )


@threads_router.post(
    "/threads/{thread_id}/talks",
    summary="Talk with the agent of the waiting review, in its own session",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def talk_with_agent(thread_id: str, body: TalkBody, caller: Caller) -> ThreadEntry:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.COMMENT)
    return await caller.threads.conversation.request_turn(
        thread.thread_id,
        turn_kind=TurnKind.STEP,
        step_key=None,
        step=None,
        input_entries={},
        client_key=body.client_request_id,
        actor=caller.principal.user_id,
        talk=body.talk(),
    )


@threads_router.post(
    "/threads/{thread_id}/turns/{turn_id}/cancel",
    summary="Cancel a turn",
    responses=THREAD_WRITE_RESPONSES,
)
async def cancel_turn(thread_id: str, turn_id: str, caller: Caller) -> TurnBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.COMMENT)
    turn = await caller.threads.conversation.cancel_turn(
        thread.thread_id, TurnId.parse(turn_id), caller.principal.user_id
    )
    return TurnBody.of(turn)


@threads_router.post(
    "/threads/{thread_id}/turns/{turn_id}/tool-approval",
    summary="Answer the tool version a turn waits for, on your PC (host only)",
    description=(
        "The server relays the answer to the PC's connector, which records it only for its "
        "own paired account and that exact waiting request, once, before it expires "
        "(connector.md TA-6). The connector's page and terminal still answer; the first "
        "answer wins."
    ),
    responses=THREAD_WRITE_RESPONSES,
)
async def answer_tool_approval(
    thread_id: str, turn_id: str, body: ToolApprovalAnswerBody, caller: Caller
) -> ToolApprovalAnsweredBody:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.COMMENT)
    outcome = await caller.threads.tool_approvals.answer(
        thread.thread_id,
        TurnId.parse(turn_id),
        request_id=body.request_id,
        choice=body.answer,
        actor=caller.principal.user_id,
    )
    return ToolApprovalAnsweredBody(outcome=outcome)


@threads_router.post(
    "/threads/{thread_id}/human-inputs",
    summary="Answer a human step",
    status_code=HTTPStatus.CREATED,
    responses=_HUMAN_INPUT_RESPONSES,
)
async def answer_human_step(thread_id: str, body: HumanInputBody, caller: Caller) -> ThreadEntry:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.COMMENT)
    return await caller.threads.conversation.record_human_input(
        thread.thread_id,
        answers_entry=body.answers_entry,
        comment=body.comment,
        choice=body.choice,
        result=body.result,
        workspace_file=body.workspace_file,
        file_metadata=body.workspace_file_metadata,
        review=body.review.answer(body.comment) if body.review is not None else None,
        memory=body.memory.answer() if body.memory is not None else None,
        client_key=body.client_request_id,
        actor=caller.principal.user_id,
    )
