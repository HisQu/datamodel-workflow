"""HTTP route of the erasure of Runs (F158 part 3): first a dry run that lists, by kind and ID,
what the named Runs and their sub-Runs hold and what keeps them, with its digest; then, with
that digest confirmed, the erasure itself. Only who may delete the project may.
No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints

from dmw.accounts import Action
from dmw.api.routes.threads.dependencies import THREAD_WRITE_RESPONSES, Caller
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId

erasures_router = APIRouter(tags=["threads"])

MAXIMUM_ROOTS = 20
"""Runs one erasure names."""
ShortText = Annotated[str, StringConstraints(min_length=1, max_length=200)]


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RunErasureBody(_Body):
    thread_ids: list[ShortText] = Field(
        min_length=1,
        max_length=MAXIMUM_ROOTS,
        description="The Runs to erase; the Runs their batches started go with them.",
    )
    dry_run: bool = Field(description="Only list what would go and what keeps them.")
    confirmed: ShortText | None = Field(
        default=None, description="The digest of the dry run a person confirmed; required to erase."
    )
    backup: ShortText | None = Field(
        default=None,
        description="The database backup taken right before; required to erase, kept in the "
        "erasure's record.",
    )


class RunErasureResultBody(_Body):
    inventory: dict[str, JsonValue] = Field(
        description="What the Runs hold and what keeps them: kinds, counts and IDs, no content."
    )
    digest: str = Field(description="Of the inventory: what a person confirms.")
    erasable: bool = Field(description="Nothing keeps the Runs and the project holds them all.")
    erased: dict[str, int] | None = Field(description="What went, by kind; `null` for a dry run.")


@erasures_router.post(
    "/projects/{project_id}/threads/erasures",
    summary="List, then erase, Runs with everything they produced (a confirmed list)",
    responses=THREAD_WRITE_RESPONSES,
)
async def erase_runs(project_id: str, body: RunErasureBody, caller: Caller) -> RunErasureResultBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.MANAGE_MEMBERS, project)
    await caller.require(Action.DELETE_PROJECT, project)
    erasure = caller.threads.run_erasure
    if erasure is None:
        raise DmwError(ErrorCode.INTERNAL_ERROR, "This server erases no Runs.")
    roots = [ThreadId.parse(thread_id) for thread_id in body.thread_ids]
    inventory = await erasure.inventory(project, roots)
    erased = None
    if not body.dry_run:
        if body.confirmed is None or body.backup is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "An erasure names the confirmed digest and the backup taken right before.",
            )
        report = await erasure.erase(
            project,
            roots,
            confirmed=body.confirmed,
            actor=caller.principal.user_id,
            backup=body.backup,
        )
        erased = {"runs": report.runs, "results": report.results, "batches": report.batches}
    return RunErasureResultBody(
        inventory=inventory.as_json(),
        digest=inventory.digest,
        erasable=inventory.erasable,
        erased=erased,
    )
