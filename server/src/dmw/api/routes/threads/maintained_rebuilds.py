"""HTTP routes of a change set's rebuild of its kept-up-to-date items, a Run of module C
(ADR-0044). Each needs `propose_change` in the change set's project, as committing to it
does (built provisionally, awaiting acceptance). No `from __future__ import annotations`:
FastAPI reads route annotations at runtime."""

from typing import Final

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.maintained_rebuild_bodies import MaintainedRebuildBody
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.threads.dependencies import (
    THREAD_WRITE_CONFLICTS,
    THREAD_WRITE_RESPONSES,
    Caller,
)
from dmw.kernel.ids import ChangeSetId, ItemId
from dmw.kernel.refs import GitObjectId

maintained_rebuilds_router = APIRouter(tags=["threads"])

_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **THREAD_WRITE_RESPONSES,
    409: problem_response_documentation(
        f"{THREAD_WRITE_CONFLICTS}; `thread_busy` while its host's PC runs a rebuild step; "
        "`content_version_conflict` (the change set moved) or `change_set_merge_conflict`."
    ),
}


class UpdateFromMainBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    expected_head: str = Field(description="The change set's head the caller saw.")


@maintained_rebuilds_router.post(
    "/change-sets/{change_set_id}/maintained-rebuild/host",
    summary="Rebuild on my PC: the caller's PC rebuilds the change set's kept-up-to-date items",
    description=(
        "A rebuild step its host's PC was not sent yet is cancelled there; one it was sent may "
        "have run and is not moved (`thread_busy`). Of two callers at once the first wins; the "
        "other's answer names the winner as host."
    ),
    responses=_RESPONSES,
)
async def rebuild_here(change_set_id: str, caller: Caller) -> MaintainedRebuildBody:
    change_set = await _permitted(change_set_id, caller)
    record = await caller.threads.maintained_rebuilds.rebuild_here(
        change_set, actor=caller.principal.user_id
    )
    return MaintainedRebuildBody.of(change_set, record.head, record)


@maintained_rebuilds_router.post(
    "/change-sets/{change_set_id}/maintained-rebuild/update-from-main",
    summary="Update from main: take what landed on main into the change set, item by item; "
    "its kept-up-to-date items are rebuilt at the new head",
    responses=_RESPONSES,
)
async def update_from_main(
    change_set_id: str, body: UpdateFromMainBody, caller: Caller
) -> MaintainedRebuildBody:
    change_set = await _permitted(change_set_id, caller)
    head, record = await caller.threads.maintained_rebuilds.update_from_main(
        change_set,
        expected_head=GitObjectId.parse(body.expected_head),
        actor=caller.principal.user_id,
    )
    return MaintainedRebuildBody.of(change_set, head, record)


@maintained_rebuilds_router.post(
    "/change-sets/{change_set_id}/maintained-rebuild/keep/{item_id}",
    summary="Keep it up to date: the change set's bindings declare the step its review offers "
    "for an artifact it leaves out of date; the item is rebuilt at the new head",
    responses=_RESPONSES,
)
async def keep_up_to_date(
    change_set_id: str, item_id: str, body: UpdateFromMainBody, caller: Caller
) -> MaintainedRebuildBody:
    change_set = await _permitted(change_set_id, caller)
    head, record = await caller.threads.maintained_rebuilds.keep_up_to_date(
        change_set,
        ItemId.parse(item_id),
        expected_head=GitObjectId.parse(body.expected_head),
        actor=caller.principal.user_id,
    )
    return MaintainedRebuildBody.of(change_set, head, record)


async def _permitted(change_set_id: str, caller: Caller) -> ChangeSetId:
    change_set = ChangeSetId.parse(change_set_id)
    project = await caller.threads.maintained_rebuilds.project_of(change_set)
    await caller.require(Action.PROPOSE_CHANGE, project)
    return change_set
