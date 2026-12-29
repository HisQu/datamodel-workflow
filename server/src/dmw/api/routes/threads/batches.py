"""HTTP routes of batch runs: preview a scope, plan, start, watch, pause, resume, cancel,
retry an item, change settings (workflows.md, As built: batch runs).

Planning and controls need `propose_change` in the project, like starting a Thread;
module C then checks that only the starter controls the batch. Reads need
`read_project`. No `from __future__ import annotations`: FastAPI reads route annotations
at runtime.
"""

from http import HTTPStatus
from typing import Annotated, Final

from fastapi import APIRouter, Query

from dmw.accounts import Action, ProjectResource
from dmw.api.routes.threads.batch_bodies import (
    BatchAcceptancesBody,
    BatchBody,
    BatchItemBody,
    BatchSettingsChangeBody,
    BulkOutcomeBody,
    DecideTogetherBody,
    PlanBatchBody,
    ProjectBatchesBody,
    ScopePreviewBody,
    ScopePreviewRequestBody,
)
from dmw.api.routes.threads.dependencies import THREAD_RESPONSES, THREAD_WRITE_RESPONSES, Caller
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import BatchId, ConnectorId, ProjectId, ThreadId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.public.batches import (
    BatchGroup,
    BatchItemState,
    BatchRecord,
    BatchRequest,
    ChosenAcceptance,
)

DEFAULT_PAGE: Final = 100
batches_router = APIRouter(tags=["batches"])


async def _batch(caller: Caller, batch_id: str, action: Action) -> BatchRecord:
    """The batch, if the caller may take `action` in its project; a batch the caller may
    not read is reported as not found."""
    batch = await caller.threads.batches.reads.batch(BatchId.parse(batch_id))
    resource = ProjectResource(batch.project_id)
    if not await caller.accounts.access.can(
        caller.principal, Action.READ_PROJECT, resource
    ) or not await _reads_batch(caller, batch):
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "No batch has this ID.",
            details={"resource_kind": "batch", "batch_id": batch_id},
        )
    await caller.require(action, batch.project_id)
    return batch


async def _reads_batch(caller: Caller, batch: BatchRecord) -> bool:
    """A batch lists its Runs: the caller reads it if they started it or read every Run of
    the project (See others' Runs)."""
    reader = caller.principal.user_id
    return batch.created_by == reader or await caller.threads.reads.visibility.sees_all(
        reader, batch.project_id
    )


async def _view(caller: Caller, batch: BatchRecord) -> BatchBody:
    return BatchBody.of(await caller.threads.batches.reads.view(batch.batch_id))


@batches_router.post(
    "/projects/{project_id}/batches/scope-preview",
    summary="Which documents or segments a scope names at a corpus version",
    responses=THREAD_RESPONSES,
)
async def preview_scope(
    project_id: str, body: ScopePreviewRequestBody, caller: Caller
) -> ScopePreviewBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    planning = caller.threads.batches.planning
    corpus_version = CollectionVersionRef.parse(body.corpus_version)
    resolved = await planning.preview(project, corpus_version, body.scope)
    takes = (
        None
        if body.workflow is None or body.content_version is None
        else await planning.takes_units(
            project,
            VersionRef.parse(body.workflow),
            CollectionVersionRef.parse(body.content_version),
            corpus_version,
            resolved,
            reader=caller.principal.user_id,
        )
    )
    return ScopePreviewBody.of(resolved, workflow_takes_units=takes)


@batches_router.post(
    "/projects/{project_id}/batches",
    summary="Plan a batch: one Workflow over the documents or segments of a scope",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def plan_batch(project_id: str, body: PlanBatchBody, caller: Caller) -> BatchBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.PROPOSE_CHANGE, project)
    batch = await caller.threads.batches.planning.create(
        BatchRequest(
            project_id=project,
            title=body.title,
            workflow=VersionRef.parse(body.workflow),
            content_version=CollectionVersionRef.parse(body.content_version),
            corpus_version=CollectionVersionRef.parse(body.corpus_version),
            scope=body.scope,
            source=body.source,
            settings=body.settings,
            thread_settings=caller.threads.starts.start_settings(body.thread_settings, body.routes),
            connector_id=ConnectorId.parse(body.connector_id),
            actor=caller.principal.user_id,
            client_key=body.client_request_id,
            child_inputs=body.input_values,
        )
    )
    return await _view(caller, batch)


@batches_router.get(
    "/projects/{project_id}/batches",
    summary="A project's batches of several documents, unfinished and finished, newest first",
    responses=THREAD_RESPONSES,
)
async def list_batches(  # noqa: PLR0913, PLR0917 - the route and its page's coordinates
    project_id: str,
    caller: Caller,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE,
    before: str | None = None,
    group: BatchGroup | None = None,
    membership: str | None = None,
) -> ProjectBatchesBody:
    """`limit`: the most finished ones; the unfinished ones only have the server's own page
    limit. `before`, a batch's ID, with its `group` and the `membership` answered with it: that
    group's batches after it. The `membership` is tied to the newest batch of the first page, so
    later arrivals change nothing; an answer with another one starts both groups again."""
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    after = None
    if before is not None and group is not None and membership is not None:
        after = (group, BatchId.parse(before), membership)
    elif (before, group, membership) != (None, None, None):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A page of batches needs `before`, its `group` and its `membership` together.",
            details={"field": "before"},
        )
    reader = caller.principal.user_id
    return ProjectBatchesBody.of(
        await caller.threads.batches.reads.list_of_project(
            project,
            reader=reader,
            sees_all=await caller.threads.reads.visibility.sees_all(reader, project),
            limit=limit,
            after=after,
        )
    )


@batches_router.get(
    "/batches/{batch_id}",
    summary="A batch: state, progress, cost so far, ETA, its connector and change sets",
    responses=THREAD_RESPONSES,
)
async def read_batch(batch_id: str, caller: Caller) -> BatchBody:
    return await _view(caller, await _batch(caller, batch_id, Action.READ_PROJECT))


@batches_router.get(
    "/batches/{batch_id}/items",
    summary="A page of a batch's items from an index, optionally of some states",
    responses=THREAD_RESPONSES,
)
async def read_batch_items(
    batch_id: str,
    caller: Caller,
    from_index: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE,
    state: Annotated[list[BatchItemState] | None, Query()] = None,
) -> list[BatchItemBody]:
    batch = await _batch(caller, batch_id, Action.READ_PROJECT)
    items = await caller.threads.batches.reads.items(
        batch.batch_id, from_index=from_index, limit=limit, states=state
    )
    return [BatchItemBody.of(item) for item in items]


@batches_router.get(
    "/batches/{batch_id}/acceptances",
    summary="A batch's results waiting at their acceptance steps, and which may be decided "
    "together",
    responses=THREAD_RESPONSES,
)
async def read_batch_acceptances(
    batch_id: str, caller: Caller, *, checked: Annotated[bool, Query()] = False
) -> BatchAcceptancesBody:
    """Each is decided in its own acceptance step; one decision for several of them is a
    bulk decision (#100, #180). An uncertain result, one waiting for its review, one that
    would close other proposals or one the caller doesn't curate stays open, with why.
    `checked`: run each remaining result's acceptance checks; one that fails them, or that
    they cannot check, stays open too."""
    batch = await _batch(caller, batch_id, Action.READ_PROJECT)
    items = await caller.threads.batches.acceptances.waiting_items(batch.batch_id)
    waiting = await caller.threads.knowledge.bulk_acceptances.of_threads(
        [item.thread_id for item in items if item.thread_id is not None],
        caller.principal.user_id,
        checked=checked,
    )
    return BatchAcceptancesBody.of(waiting, items)


@batches_router.post(
    "/batches/{batch_id}/acceptances",
    summary="Accept or reject chosen waiting results of a batch with one decision",
    responses=THREAD_WRITE_RESPONSES,
)
async def decide_batch_acceptances(
    batch_id: str, body: DecideTogetherBody, caller: Caller
) -> BulkOutcomeBody:
    """Each chosen result's own acceptance step gets the answer, marked as one decision
    (#100). A result its step refuses stays open and is listed with why."""
    batch = await _batch(caller, batch_id, Action.READ_PROJECT)
    outcome = await caller.threads.batches.acceptances.decide_together(
        batch.batch_id,
        [ChosenAcceptance(ThreadId.parse(c.thread_id), c.request_entry) for c in body.results],
        choice=body.choice,
        comment=body.comment,
        actor=caller.principal.user_id,
        request_key=body.client_request_id,
    )
    return BulkOutcomeBody.of(outcome)


@batches_router.post(
    "/batches/{batch_id}/start",
    summary="Start a planned batch on its connector (its starter only)",
    responses=THREAD_WRITE_RESPONSES,
)
async def start_batch(batch_id: str, caller: Caller) -> BatchBody:
    batch = await _batch(caller, batch_id, Action.PROPOSE_CHANGE)
    await caller.threads.batches.controls.start(batch.batch_id, caller.principal.user_id)
    return await _view(caller, batch)


@batches_router.post(
    "/batches/{batch_id}/pause",
    summary="Start no new item; items already running finish (its starter only)",
    responses=THREAD_WRITE_RESPONSES,
)
async def pause_batch(batch_id: str, caller: Caller) -> BatchBody:
    batch = await _batch(caller, batch_id, Action.PROPOSE_CHANGE)
    await caller.threads.batches.controls.pause(batch.batch_id, caller.principal.user_id)
    return await _view(caller, batch)


@batches_router.post(
    "/batches/{batch_id}/resume",
    summary="Resume a paused batch (its starter only)",
    responses=THREAD_WRITE_RESPONSES,
)
async def resume_batch(batch_id: str, caller: Caller) -> BatchBody:
    batch = await _batch(caller, batch_id, Action.PROPOSE_CHANGE)
    await caller.threads.batches.controls.resume(batch.batch_id, caller.principal.user_id)
    return await _view(caller, batch)


@batches_router.post(
    "/batches/{batch_id}/cancel",
    summary="Cancel the batch and the open turns of its running items (its starter only)",
    responses=THREAD_WRITE_RESPONSES,
)
async def cancel_batch(batch_id: str, caller: Caller) -> BatchBody:
    batch = await _batch(caller, batch_id, Action.PROPOSE_CHANGE)
    await caller.threads.batches.controls.cancel(batch.batch_id, caller.principal.user_id)
    return await _view(caller, batch)


@batches_router.post(
    "/batches/{batch_id}/items/{index}/retry",
    summary="Run a failed item again as a new attempt (its starter only)",
    responses=THREAD_WRITE_RESPONSES,
)
async def retry_batch_item(batch_id: str, index: int, caller: Caller) -> BatchItemBody:
    batch = await _batch(caller, batch_id, Action.PROPOSE_CHANGE)
    item = await caller.threads.batches.controls.retry_item(
        batch.batch_id, index, caller.principal.user_id
    )
    return BatchItemBody.of(item)


@batches_router.patch(
    "/batches/{batch_id}/settings",
    summary="Change how many items run at once and what happens at human steps",
    responses=THREAD_WRITE_RESPONSES,
)
async def change_batch_settings(
    batch_id: str, body: BatchSettingsChangeBody, caller: Caller
) -> BatchBody:
    batch = await _batch(caller, batch_id, Action.PROPOSE_CHANGE)
    await caller.threads.batches.controls.change_settings(
        batch.batch_id,
        caller.principal.user_id,
        concurrency=body.concurrency,
        human_steps=body.human_steps,
    )
    return await _view(caller, batch)
