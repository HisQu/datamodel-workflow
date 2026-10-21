"""HTTP routes of memories: the catalogue, keeping a passage, confirming, retiring,
restoring and deleting, the project's agent memory policy, and **Run cleanup now**
(memory.md MEM-2, MEM-6, MEM-7).

Module A's project actions are asked here first; module C then applies its own rules (a
personal memory is its owner's alone; retiring and deleting is for the owner or a project
administrator). Who confirms project memories (`propose_change`) and who sets the policy
(`manage_members`) is built provisionally, awaiting acceptance. No `from __future__ import
annotations`: FastAPI reads route annotations at runtime.
"""

from dataclasses import dataclass
from http import HTTPStatus
from typing import Annotated, Final

from fastapi import APIRouter, Query

from dmw.accounts import Action, ProjectResource
from dmw.api.routes.threads.dependencies import THREAD_RESPONSES, THREAD_WRITE_RESPONSES, Caller
from dmw.api.routes.threads.memory_bodies import (
    CleanupReportBody,
    KeepMemoryBody,
    MemoryAction,
    MemoryBody,
    MemoryPolicyBody,
    MemoryPolicyViewBody,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import MemoryId, ProjectId
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads import (
    Memory,
    MemoryActor,
    MemoryDraft,
    MemoryReading,
    MemoryScope,
    MemoryState,
    SourceDraft,
)

DEFAULT_STATES: Final = (MemoryState.PROPOSED, MemoryState.ACTIVE, MemoryState.STALE)
memories_router = APIRouter(tags=["memories"])


@dataclass(frozen=True, slots=True)
class _Rights:
    """What the caller may do with memories in one project, asked of module A once."""

    actor: MemoryActor
    may_propose: bool
    """Holds `propose_change`: confirms project proposals (built provisionally)."""


async def _rights(caller: Caller, project: ProjectId) -> _Rights:
    resource = ProjectResource(project)
    return _Rights(
        actor=MemoryActor(
            user_id=caller.principal.user_id,
            administers_project=await caller.administers(project),
        ),
        may_propose=await caller.accounts.access.can(
            caller.principal, Action.PROPOSE_CHANGE, resource
        ),
    )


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


def _body(reading: MemoryReading, rights: _Rights) -> MemoryBody:
    memory = reading.memory
    owner = memory.owner_user_id == rights.actor.user_id
    project_scope = memory.scope is MemoryScope.PROJECT
    return MemoryBody.of(
        reading,
        may_change=owner or (project_scope and rights.actor.administers_project),
        may_confirm=memory.state is MemoryState.PROPOSED
        and (rights.may_propose if project_scope else owner),
    )


@memories_router.get(
    "/projects/{project_id}/memories",
    summary="The memory catalogue: project memories and your personal ones, newest change first",
    responses=THREAD_RESPONSES,
)
async def list_memories(
    project_id: str,
    caller: Caller,
    state: Annotated[list[MemoryState] | None, Query()] = None,
    scope: MemoryScope | None = None,
) -> list[MemoryBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    rights = await _rights(caller, project)
    readings = await caller.threads.memories.memories.catalogue(
        project, rights.actor.user_id, states=state or DEFAULT_STATES, scope=scope
    )
    return [_body(reading, rights) for reading in readings]


@memories_router.post(
    "/projects/{project_id}/memories",
    summary="Keep a memory: a title, an optional note and the exact passages it rests on",
    status_code=HTTPStatus.CREATED,
    responses=THREAD_WRITE_RESPONSES,
)
async def keep_memory(project_id: str, body: KeepMemoryBody, caller: Caller) -> MemoryBody:
    project = ProjectId.parse(project_id)
    await caller.require(
        Action.COMMENT if body.scope is MemoryScope.PROJECT else Action.READ_PROJECT, project
    )
    memories = caller.threads.memories.memories
    memory = await memories.keep(
        project,
        MemoryDraft(
            scope=body.scope,
            title=body.title,
            note=body.note,
            sources=tuple(
                SourceDraft(
                    entry=ThreadEntryRef.parse(source.entry),
                    quote=source.quote,
                    occurrence=source.occurrence,
                )
                for source in body.sources
            ),
        ),
        caller.principal.user_id,
    )
    return _body(await memories.reading(memory), await _rights(caller, project))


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
    if memory.scope is MemoryScope.PROJECT and action in {
        MemoryAction.CONFIRM,
        MemoryAction.DISCARD,
    }:
        await caller.require(Action.PROPOSE_CHANGE, project)
    rights = await _rights(caller, project)
    memories = caller.threads.memories.memories
    changed = await memories.change(memory.memory_id, action.event, rights.actor)
    return _body(await memories.reading(changed), rights)


@memories_router.delete(
    "/projects/{project_id}/memories/{memory_id}",
    summary="Delete a memory now; its Thread passages stay",
    status_code=HTTPStatus.NO_CONTENT,
    responses=THREAD_WRITE_RESPONSES,
)
async def delete_memory(project_id: str, memory_id: str, caller: Caller) -> None:
    project = ProjectId.parse(project_id)
    memory = await _memory(caller, project, memory_id)
    rights = await _rights(caller, project)
    await caller.threads.memories.memories.delete(memory.memory_id, rights.actor)


@memories_router.get(
    "/projects/{project_id}/memory-policy",
    summary="What becomes of a memory an agent saves, per scope",
    responses=THREAD_RESPONSES,
)
async def read_memory_policy(project_id: str, caller: Caller) -> MemoryPolicyViewBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    policy = await caller.threads.memories.memories.policy(project)
    return MemoryPolicyViewBody.of(policy, may_change=await caller.administers(project))


@memories_router.put(
    "/projects/{project_id}/memory-policy",
    summary="Set the project's agent memory policy (project administrators)",
    responses=THREAD_WRITE_RESPONSES,
)
async def set_memory_policy(
    project_id: str, body: MemoryPolicyBody, caller: Caller
) -> MemoryPolicyViewBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.MANAGE_MEMBERS, project)
    policy = await caller.threads.memories.memories.set_policy(
        project, body.policy(), (await _rights(caller, project)).actor
    )
    return MemoryPolicyViewBody.of(policy, may_change=True)


@memories_router.post(
    "/projects/{project_id}/memories/cleanup",
    summary="Run the memory cleanup now with the configured periods (project administrators)",
    responses=THREAD_WRITE_RESPONSES,
)
async def run_memory_cleanup(project_id: str, caller: Caller) -> CleanupReportBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.MANAGE_MEMBERS, project)
    return CleanupReportBody.of(await caller.threads.memories.cleanup.run_now(project))
