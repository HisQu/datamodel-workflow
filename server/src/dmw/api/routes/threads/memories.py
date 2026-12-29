"""HTTP routes of memories: the catalogue, keeping a passage, confirming, retiring,
restoring and deleting, and **Run cleanup now** (memory.md MEM-2, MEM-6, MEM-7).

Every memory is its owner's alone (J-01 (a)): the catalogue lists the caller's own, and
another person's memory is not found. Reading needs `read_project`, asked here. Every
change is decided by the memories service (ADR-0031 D5),
so these routes add no second check. No `from __future__ import annotations`:
FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus
from typing import Annotated, Final

from fastapi import APIRouter, Query

from dmw.accounts import Action
from dmw.api.routes.threads.dependencies import THREAD_RESPONSES, THREAD_WRITE_RESPONSES, Caller
from dmw.api.routes.threads.memory_bodies import (
    CleanupReportBody,
    EditMemoryBody,
    KeepMemoryBody,
    MemoryAction,
    MemoryBody,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import MemoryId, ProjectId, ThreadId
from dmw.threads import Memory, MemoryReading, MemoryState, may_change

DEFAULT_STATES: Final = (MemoryState.PROPOSED, MemoryState.ACTIVE, MemoryState.STALE)
memories_router = APIRouter(tags=["memories"])


async def _memory(caller: Caller, project: ProjectId, memory_id: str) -> Memory:
    """The memory, if it is in this project and the caller may see it."""
    await caller.require(Action.READ_PROJECT, project)
    memory = await caller.threads.memories.memories.visible(
        MemoryId.parse(memory_id), caller.principal.user_id
    )
    if memory.project_id != project:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "No memory has this ID.",
            details={"resource_kind": "memory", "memory_id": memory_id},
        )
    return memory


async def _read(memory: Memory, caller: Caller) -> MemoryBody:
    """The memory with the passages the caller may read."""
    memories = caller.threads.memories.memories
    return _body(await memories.reading(memory, caller.principal.user_id), caller)


def _body(reading: MemoryReading, caller: Caller) -> MemoryBody:
    user = caller.principal.user_id
    return MemoryBody.of(
        reading,
        may_change=may_change(reading.memory, user),
        may_confirm=reading.may_confirm(user),
        may_discard=reading.may_discard(user),
    )


@memories_router.get(
    "/projects/{project_id}/memories",
    summary="The memory catalogue: your own memories in the project, newest change first",
    responses=THREAD_RESPONSES,
)
async def list_memories(
    project_id: str,
    caller: Caller,
    state: Annotated[list[MemoryState] | None, Query()] = None,
    attached_to: Annotated[
        str | None,
        Query(description="Only the memories kept from this Thread, with their own Threads."),
    ] = None,
    kept_in: Annotated[
        str | None,
        Query(description="Only the memory this Thread keeps: a memory's own Thread."),
    ] = None,
) -> list[MemoryBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    readings = await caller.threads.memories.memories.catalogue(
        project,
        caller.principal.user_id,
        states=state or DEFAULT_STATES,
        attached_to=ThreadId.parse(attached_to) if attached_to is not None else None,
        kept_in=ThreadId.parse(kept_in) if kept_in is not None else None,
    )
    return [_body(reading, caller) for reading in readings]


@memories_router.get(
    "/memories",
    summary="Your own memories in every project you may read now, newest change first",
    responses=THREAD_RESPONSES,
)
async def list_own_memories(
    caller: Caller, state: Annotated[list[MemoryState] | None, Query()] = None
) -> list[MemoryBody]:
    """Whose they are is the signed-in account, never a parameter. Memories in projects you
    can no longer read are left out."""
    readings = await caller.threads.memories.memories.catalogue_of_every_project(
        caller.principal.user_id,
        states=state or DEFAULT_STATES,
        readable=caller.readable_projects,
    )
    return [_body(reading, caller) for reading in readings]


@memories_router.post(
    "/projects/{project_id}/memories",
    summary="Keep a memory outside a Thread (API clients): it gets its own small Thread",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def keep_memory(project_id: str, body: KeepMemoryBody, caller: Caller) -> MemoryBody:
    project = ProjectId.parse(project_id)
    memories = caller.threads.memories.memories
    kept = await memories.keep(project, body.draft(), caller.principal.user_id)
    return await _read(await caller.threads.memory_threads.ensure_keep_thread(kept), caller)


@memories_router.get(
    "/projects/{project_id}/memories/{memory_id}",
    summary="One of your memories with its passages",
    responses=THREAD_RESPONSES,
)
async def read_memory(project_id: str, memory_id: str, caller: Caller) -> MemoryBody:
    project = ProjectId.parse(project_id)
    return await _read(await _memory(caller, project, memory_id), caller)


@memories_router.patch(
    "/projects/{project_id}/memories/{memory_id}",
    summary="Edit a memory's title and note, from its Thread or a Workflow view",
    responses=THREAD_WRITE_RESPONSES,
)
async def edit_memory(
    project_id: str, memory_id: str, body: EditMemoryBody, caller: Caller
) -> MemoryBody:
    project = ProjectId.parse(project_id)
    memory = await _memory(caller, project, memory_id)
    memories = caller.threads.memories.memories
    edited = await memories.edit(
        memory.memory_id, title=body.title, note=body.note, actor=caller.principal.user_id
    )
    return await _read(edited, caller)


@memories_router.post(
    "/projects/{project_id}/memories/{memory_id}/{action}",
    summary="Confirm, discard, keep, retire or restore a memory",
    responses=THREAD_WRITE_RESPONSES,
)
async def change_memory(
    project_id: str, memory_id: str, action: MemoryAction, caller: Caller
) -> MemoryBody:
    project = ProjectId.parse(project_id)
    memory = await _memory(caller, project, memory_id)
    memories = caller.threads.memories.memories
    actor = caller.principal.user_id
    # A decision on a proposal answers its waiting review step, so its Thread settles too.
    changed = (
        await caller.threads.memory_threads.decide(memory.memory_id, action.event, actor)
        if action in {MemoryAction.CONFIRM, MemoryAction.DISCARD}
        else await memories.change(memory.memory_id, action.event, actor)
    )
    return await _read(changed, caller)


@memories_router.delete(
    "/projects/{project_id}/memories/{memory_id}",
    summary="Delete a memory now; its Thread passages stay",
    status_code=HTTPStatus.NO_CONTENT,
    responses=THREAD_WRITE_RESPONSES,
)
async def delete_memory(project_id: str, memory_id: str, caller: Caller) -> None:
    project = ProjectId.parse(project_id)
    memory = await _memory(caller, project, memory_id)
    await caller.threads.memories.memories.delete(memory.memory_id, caller.principal.user_id)


@memories_router.post(
    "/projects/{project_id}/memories/cleanup",
    summary="Run the memory cleanup now with the configured periods (project administrators)",
    responses=THREAD_WRITE_RESPONSES,
)
async def run_memory_cleanup(project_id: str, caller: Caller) -> CleanupReportBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.MANAGE_MEMBERS, project)
    return CleanupReportBody.of(await caller.threads.memories.cleanup.run_now(project))
