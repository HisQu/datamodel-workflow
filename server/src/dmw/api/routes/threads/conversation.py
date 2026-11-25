"""HTTP routes of Threads: start, list, read, page, search, fork, and writing in a Thread
(threads.md, Provided interface). Every write carries the client's idempotency key and
answers with problem details. No `from __future__ import annotations`: FastAPI reads route
annotations at runtime.
"""

from http import HTTPStatus
from typing import Annotated, Final

from fastapi import APIRouter, Query

from dmw.accounts import AccessAction, Action
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.content.dependencies import RequestLanguage
from dmw.api.routes.content.project_content.process_contracts import PreparedWorkflowBody
from dmw.api.routes.threads.bodies import (
    EntriesPageBody,
    HumanInputBody,
    PostMessageBody,
    RequestTurnBody,
    SearchHitBody,
    StartPreparationBody,
    StartPresentationBody,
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
from dmw.api.routes.threads.workflow_choice_bodies import (
    RecentWorkflowsBody,
    RecentWorkflowsQuestionBody,
    StartDecisionQuestionBody,
    StartWorkflowsBody,
    StartWorkflowsQuestionBody,
)
from dmw.api.threads_people import run_actions
from dmw.content.public.process import WorkflowPurpose
from dmw.kernel.ids import ItemId, ProjectId, ThreadId, TurnId
from dmw.kernel.refs import VersionRef
from dmw.threads import ThreadEntry, ThreadListing, TurnKind, fork_refusal

DEFAULT_PAGE: Final = 100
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
    await caller.require(await _start_action(caller, project, workflow), project)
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
    "/projects/{project_id}/document-presentations",
    summary="Start the project's presentation of one document: a run of its Workflow that "
    "presents documents, bound to the hosted source that Workflow reads (F84 D-07)",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def start_presentation(
    project_id: str, body: StartPresentationBody, caller: Caller
) -> ThreadBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.PROPOSE_CHANGE, project)
    thread_id = await caller.threads.knowledge.presentations.start(
        project,
        corpus_version=None,
        subject=body.subject,
        actor=caller.principal.user_id,
        client_key=body.client_request_id,
    )
    return await overview_body(caller, thread_id)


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
        project, VersionRef.parse(body.workflow), body.bindings, body.input_values
    )
    return PreparedWorkflowBody.of(prepared, language)


@threads_router.post(
    "/projects/{project_id}/threads/start-workflows",
    summary="The Workflows a start on these bindings can follow: started from documents, "
    "those that take them; writes nothing",
    responses=THREAD_RESPONSES,
)
async def start_workflows(
    project_id: str, body: StartWorkflowsQuestionBody, caller: Caller
) -> StartWorkflowsBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    workflows = await caller.threads.starts.start_workflows(project, body.bindings)
    return StartWorkflowsBody(workflows=[str(reference) for reference in workflows])


@threads_router.post(
    "/projects/{project_id}/threads/recent-workflows",
    summary="Of the Workflow items named, those the project's Threads were started from, "
    "newest start first, each once: what a Workflow list offers as recently used; writes "
    "nothing",
    responses=THREAD_RESPONSES,
)
async def recent_workflows(
    project_id: str, body: RecentWorkflowsQuestionBody, caller: Caller
) -> RecentWorkflowsBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    items = await caller.threads.reads.recent_workflows(
        project, frozenset(ItemId.parse(item) for item in body.among), limit=body.limit
    )
    return RecentWorkflowsBody(workflows=[str(item) for item in items])


@threads_router.post(
    "/projects/{project_id}/threads/start-decision",
    summary="Whether the caller may start a Run of the Workflow on these bindings: allowed, or "
    "refused, as the start route refuses the same people, for the first permission the "
    "Workflow's steps need that they lack, else for the start's own, with what would open it; "
    "writes nothing",
    responses=THREAD_RESPONSES,
)
async def start_decision(
    project_id: str, body: StartDecisionQuestionBody, caller: Caller
) -> AccessAction:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    workflow = VersionRef.parse(body.workflow)
    starting = await _start_action(caller, project, workflow)
    needs = await caller.threads.starts.needs_of(project, workflow, body.bindings.content_version)
    # What the Workflow needs is named first: it is what the start is about, such as releasing,
    # and a person lacking it and the start's own right learns the larger need, not the smaller
    # one first (the orchestrator's walk 4 on 07cdaf562, l-en-03).
    return await caller.decision(project, (*run_actions(needs), starting))


async def _start_action(caller: Caller, project: ProjectId, workflow: VersionRef | None) -> Action:
    """Starting a Thread needs `propose_change`; starting "Keep a memory" needs reading
    only, because its keep step's answer is decided by the memories service, by scope
    (ADR-0031 D5: every member may keep by default, a personal memory with reading). Its
    Workflow is read only after the caller may read the project and it is the project's."""
    if workflow is None:
        return Action.PROPOSE_CHANGE
    await caller.require(Action.READ_PROJECT, project)
    purpose = await caller.threads.starts.purpose_of(project, workflow)
    return Action.READ_PROJECT if purpose is WorkflowPurpose.KEEP_MEMORY else Action.PROPOSE_CHANGE


@threads_router.get(
    "/projects/{project_id}/threads",
    summary="A project's Threads, most recently active first, with each one's status",
    responses=THREAD_RESPONSES,
)
async def list_threads(
    project_id: str, caller: Caller, limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE
) -> list[ThreadListing]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    return await caller.threads.reads.list_threads(project, limit=limit)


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
        thread.thread_id, body.step_key, values=body.input_values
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
    return await caller.threads.reads.forks_of(thread.thread_id)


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
    hits = await caller.threads.reads.search(readable, query, limit=limit)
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
        thread.thread_id, body.request(), caller.principal.user_id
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
        review=body.review.answer(body.comment) if body.review is not None else None,
        memory=body.memory.answer() if body.memory is not None else None,
        client_key=body.client_request_id,
        actor=caller.principal.user_id,
    )
