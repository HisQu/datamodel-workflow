"""HTTP routes of what a Thread's start can follow, asked before it starts: the Workflows a start
on these bindings can follow, the ones started most recently (F28, F123), the annotation sets it may
give an annotations input (#230), whether the caller may start one, and what holds every start
in the project (threads.md, Provided interface). They write
nothing. No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from fastapi import APIRouter

from dmw.accounts import AccessAction, Action
from dmw.api.routes.threads.dependencies import THREAD_RESPONSES, Caller
from dmw.api.routes.threads.workflow_choice_bodies import (
    AnnotationSetChoiceBody,
    AnnotationSetChoiceListBody,
    RecentWorkflowsBody,
    RecentWorkflowsQuestionBody,
    StartDecisionQuestionBody,
    StartHoldBody,
    StartWorkflowsBody,
    StartWorkflowsQuestionBody,
)
from dmw.api.threads_people import run_actions
from dmw.content.public.process import WorkflowPurpose
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.refs import VersionRef

workflow_choice_router = APIRouter(tags=["threads"])


@workflow_choice_router.post(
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
    workflows = await caller.threads.starts.start_workflows(
        project, body.bindings, reader=caller.principal.user_id
    )
    return StartWorkflowsBody(workflows=[str(reference) for reference in workflows])


@workflow_choice_router.post(
    "/projects/{project_id}/threads/annotation-sets",
    summary="The annotation sets a Run on these bindings may give an annotations input: those "
    "on its documents, each with its fit as module B decides it, fitting first (#230); writes "
    "nothing",
    responses=THREAD_RESPONSES,
)
async def annotation_set_choices(
    project_id: str, body: StartWorkflowsQuestionBody, caller: Caller
) -> AnnotationSetChoiceListBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    await caller.threads.starts.check_bindings(
        project, body.bindings, reader=caller.principal.user_id
    )
    choices = await caller.threads.reads.annotation_set_choices(body.bindings)
    return AnnotationSetChoiceListBody(
        items=[AnnotationSetChoiceBody.of(choice) for choice in choices]
    )


@workflow_choice_router.post(
    "/projects/{project_id}/threads/recent-workflows",
    summary="Of the Workflow items named, those the Threads you read in the project were started "
    "from, newest start first, each once: what a Workflow list offers as recently used; writes "
    "nothing",
    responses=THREAD_RESPONSES,
)
async def recent_workflows(
    project_id: str, body: RecentWorkflowsQuestionBody, caller: Caller
) -> RecentWorkflowsBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    items = await caller.threads.reads.recent_workflows(
        project,
        frozenset(ItemId.parse(item) for item in body.among),
        reader=caller.principal.user_id,
        limit=body.limit,
    )
    return RecentWorkflowsBody(workflows=[str(item) for item in items])


@workflow_choice_router.post(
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
    starting = await start_action(caller, project, workflow)
    needs = await caller.threads.starts.needs_of(project, workflow, body.bindings.content_version)
    # What the Workflow needs is named first: it is what the start is about, such as releasing,
    # and a person lacking it and the start's own right learns the larger need, not the smaller
    # one first (the orchestrator's walk 4 on 07cdaf562, l-en-03).
    return await caller.decision(project, (*run_actions(needs), starting))


@workflow_choice_router.get(
    "/projects/{project_id}/threads/start-hold",
    summary="What holds every new Run in the project, as the start route refuses one for it: "
    "the move to the DMW process ontology 1.0.0, with the items it names and the open system "
    "change it waits for; null where nothing holds it; writes nothing",
    responses=THREAD_RESPONSES,
)
async def start_hold(project_id: str, caller: Caller) -> StartHoldBody | None:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    hold = await caller.threads.reads.start_hold(project)
    if hold is None:
        return None
    return StartHoldBody(
        waits_for_curators=hold.waits_for_curators,
        items=hold.items,
        change_set_id=None if hold.change_set_id is None else str(hold.change_set_id),
    )


async def start_action(caller: Caller, project: ProjectId, workflow: VersionRef | None) -> Action:
    """Starting a Thread needs `propose_change`; starting "Keep a memory" needs reading
    only, because its keep step's answer is decided by the memories service, by scope
    (ADR-0031 D5: every member may keep by default, a personal memory with reading). Its
    Workflow is read only after the caller may read the project and it is the project's."""
    if workflow is None:
        return Action.PROPOSE_CHANGE
    await caller.require(Action.READ_PROJECT, project)
    purpose = await caller.threads.starts.purpose_of(project, workflow)
    return Action.READ_PROJECT if purpose is WorkflowPurpose.KEEP_MEMORY else Action.PROPOSE_CHANGE
