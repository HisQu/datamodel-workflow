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
    BatchBody,
    BatchItemBody,
    BatchListingBody,
    BatchSettingsChangeBody,
    PlanBatchBody,
    ScopePreviewBody,
    ScopePreviewRequestBody,
)
from dmw.api.routes.threads.dependencies import THREAD_RESPONSES, THREAD_WRITE_RESPONSES, Caller
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import BatchId, ConnectorId, ProjectId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads import BatchItemState, BatchRecord, BatchRequest

DEFAULT_PAGE: Final = 100
batches_router = APIRouter(tags=["batches"])


async def _batch(caller: Caller, batch_id: str, action: Action) -> BatchRecord:
    """The batch, if the caller may take `action` in its project; a batch the caller may
    not read is reported as not found."""
    batch = await caller.threads.batches.reads.batch(BatchId.parse(batch_id))
    resource = ProjectResource(batch.project_id)
    if not await caller.accounts.access.can(caller.principal, Action.READ_PROJECT, resource):
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "No batch has this ID.",
            details={"resource_kind": "batch", "batch_id": batch_id},
        )
    await caller.require(action, batch.project_id)
    return batch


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
    resolved = await caller.threads.batches.planning.preview(
        project, CollectionVersionRef.parse(body.corpus_version), body.scope
    )
    return ScopePreviewBody.of(resolved)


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
            thread_settings=body.thread_settings,
            connector_id=ConnectorId.parse(body.connector_id),
            actor=caller.principal.user_id,
            client_key=body.client_request_id,
        )
    )
    return await _view(caller, batch)


@batches_router.get(
    "/projects/{project_id}/batches",
    summary="A project's batches, newest first, with their item counts",
    responses=THREAD_RESPONSES,
)
async def list_batches(
    project_id: str, caller: Caller, limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE
) -> list[BatchListingBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    listings = await caller.threads.batches.reads.list_of_project(project, limit=limit)
    return [BatchListingBody.of(listing) for listing in listings]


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
