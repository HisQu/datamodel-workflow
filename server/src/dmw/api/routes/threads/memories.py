"""HTTP routes of memories: the catalogue, keeping a passage, confirming, retiring,
restoring and deleting, the project's agent memory policy, and **Run cleanup now**
(memory.md MEM-2, MEM-6, MEM-7).

Reading needs `read_project`, asked here. Every change is decided by the memories service
from module A's memory actions and the project's rules (ADR-0031 D5, built provisionally,
awaiting acceptance), so these routes add no second check. No `from __future__ import
annotations`: FastAPI reads route annotations at runtime.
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
    MemoryPolicyBody,
    MemoryPolicyViewBody,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import MemoryId, ProjectId, ThreadId
from dmw.threads import (
    Memory,
    MemoryReading,
    MemoryRights,
    MemoryScope,
    MemoryState,
    may_change,
    may_confirm,
)

DEFAULT_STATES: Final = (MemoryState.PROPOSED, MemoryState.ACTIVE, MemoryState.STALE)
memories_router = APIRouter(tags=["memories"])


async def _rights(caller: Caller, project: ProjectId) -> MemoryRights:
    return await caller.threads.memories.memories.rights(project, caller.principal.user_id)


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


def _body(reading: MemoryReading, caller: Caller, rights: MemoryRights) -> MemoryBody:
    user = caller.principal.user_id
    return MemoryBody.of(
        reading,
        may_change=may_change(reading.memory, user, rights),
        may_confirm=may_confirm(reading.memory, user, rights),
    )


@memories_router.get(
    "/projects/{project_id}/memories",
    summary="The memory catalogue: project memories and your personal ones, newest change first",
    responses=THREAD_RESPONSES,
)
async def list_memories(  # noqa: PLR0913, PLR0917 - the route and its query filters
    project_id: str,
    caller: Caller,
    state: Annotated[list[MemoryState] | None, Query()] = None,
    scope: MemoryScope | None = None,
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
    rights = await _rights(caller, project)
    readings = await caller.threads.memories.memories.catalogue(
        project,
        caller.principal.user_id,
        states=state or DEFAULT_STATES,
        scope=scope,
        attached_to=ThreadId.parse(attached_to) if attached_to is not None else None,
        kept_in=ThreadId.parse(kept_in) if kept_in is not None else None,
    )
    return [_body(reading, caller, rights) for reading in readings]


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
    memory = await caller.threads.memory_threads.ensure_keep_thread(kept)
    return _body(await memories.reading(memory), caller, await _rights(caller, project))


@memories_router.get(
    "/projects/{project_id}/memories/{memory_id}",
    summary="One memory with its passages: a project one for every reader, a personal one "
    "for its owner",
    responses=THREAD_RESPONSES,
)
async def read_memory(project_id: str, memory_id: str, caller: Caller) -> MemoryBody:
    project = ProjectId.parse(project_id)
    memory = await _memory(caller, project, memory_id)
    memories = caller.threads.memories.memories
    return _body(await memories.reading(memory), caller, await _rights(caller, project))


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
    return _body(await memories.reading(edited), caller, await _rights(caller, project))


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
    return _body(await memories.reading(changed), caller, await _rights(caller, project))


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


@memories_router.get(
    "/projects/{project_id}/memory-policy",
    summary="What becomes of a project memory an agent saves in this project",
    responses=THREAD_RESPONSES,
)
async def read_memory_policy(project_id: str, caller: Caller) -> MemoryPolicyViewBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    memories = caller.threads.memories.memories
    rights = await memories.rights(project, caller.principal.user_id)
    return MemoryPolicyViewBody(
        project=await memories.policy(project), may_change=rights.administer
    )


@memories_router.put(
    "/projects/{project_id}/memory-policy",
    summary="Set the project's agent memory policy (project administrators)",
    responses=THREAD_WRITE_RESPONSES,
)
async def set_memory_policy(
    project_id: str, body: MemoryPolicyBody, caller: Caller
) -> MemoryPolicyViewBody:
    project = ProjectId.parse(project_id)
    policy = await caller.threads.memories.memories.set_policy(
        project, body.project, caller.principal.user_id
    )
    return MemoryPolicyViewBody(project=policy, may_change=True)


@memories_router.post(
    "/projects/{project_id}/memories/cleanup",
    summary="Run the memory cleanup now with the configured periods (project administrators)",
    responses=THREAD_WRITE_RESPONSES,
)
async def run_memory_cleanup(project_id: str, caller: Caller) -> CleanupReportBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.MANAGE_MEMBERS, project)
    return CleanupReportBody.of(await caller.threads.memories.cleanup.run_now(project))
