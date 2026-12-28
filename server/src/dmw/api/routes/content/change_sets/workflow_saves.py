"""Save as Workflow: a Thread's path proposed as a Workflow change set (reviews.md R-8,
FR-WF-3). Module C reads the path and builds the definitions; module B proposes them. The
result is a change set for review, so the route sits with the change-set routes.

Needs `propose_change` in the Thread's project; which entries a save takes, whoever reads the
Run may ask.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus
from typing import Final, Literal, Self

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.content.change_sets.change_set_bodies import ChangeSetViewBody
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    CONTENT_WRITE_RESPONSES,
    Caller,
)
from dmw.api.run_reading import readable_run
from dmw.content.public.process import StepStart
from dmw.kernel.ids import ThreadId
from dmw.threads import SavedWorkflow, WorkflowPick
from dmw.threads.public.workflow_saves import PickedKind, SaveOffer

SAVE_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **CONTENT_WRITE_RESPONSES,
    422: problem_response_documentation(
        "`request_validation_failed`, `invalid_value` (a pick is not a finished step) or "
        "`definition_invalid` (for example a required input no picked step produced)."
    ),
}


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class WorkflowPickBody(_Body):
    entry: int = Field(ge=1, description="A turn request or human step entry on the path.")
    key: str | None = Field(default=None, description="The step's key; derived if null.")
    start: Literal["automatic", "on_request"]


class WorkflowSaveBody(_Body):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=10_000)
    saved_at: int = Field(ge=1, description="The entry the Workflow is saved at (derived_from).")
    steps: list[WorkflowPickBody] = Field(min_length=1, description="In path order.")


class SavedStepBody(_Body):
    key: str
    entry: int
    step: str = Field(description="The pinned step version.")
    created_prompt: str | None
    created_step: str | None


class SavedWorkflowBody(_Body):
    change_set: ChangeSetViewBody
    steps: list[SavedStepBody]

    @classmethod
    def of(cls, saved: SavedWorkflow) -> Self:
        return cls(
            change_set=ChangeSetViewBody.of(saved.change_set),
            steps=[
                SavedStepBody(
                    key=step.key,
                    entry=step.entry_number,
                    step=step.step,
                    created_prompt=str(step.created_prompt) if step.created_prompt else None,
                    created_step=str(step.created_step) if step.created_step else None,
                )
                for step in saved.steps
            ],
        )


class SaveCandidateBody(_Body):
    entry: int
    kind: PickedKind
    step_key: str | None = Field(description="The step key it ran under; null for a reply.")
    preview: str = Field(description="The start of a reply's first message; empty for a step.")
    default_start: StepStart = Field(description="How the saved step starts unless changed.")


class SaveOfferBody(_Body):
    saved_at: int = Field(description="The Run's last entry, which the save is made at.")
    candidates: list[SaveCandidateBody] = Field(
        description="Every entry of the path the save accepts as a step, in path order."
    )

    @classmethod
    def of(cls, offer: SaveOffer) -> Self:
        return cls(
            saved_at=offer.saved_at,
            candidates=[
                SaveCandidateBody(
                    entry=candidate.entry_number,
                    kind=candidate.kind,
                    step_key=candidate.step_key,
                    preview=candidate.preview,
                    default_start=candidate.default_start,
                )
                for candidate in offer.candidates
            ],
        )


workflow_saves_router = APIRouter(tags=["change sets"])


@workflow_saves_router.get(
    "/threads/{thread_id}/workflow-saves/candidates",
    summary="The entries of the Run's path a save as a Workflow accepts as steps",
    responses=CONTENT_READ_RESPONSES,
)
async def save_candidates(thread_id: str, request: Request, caller: Caller) -> SaveOfferBody:
    threads = application_resources(request).threads
    thread = await readable_run(
        caller.accounts, threads, caller.principal, ThreadId.parse(thread_id)
    )
    return SaveOfferBody.of(await threads.workflow_saving.save_offer(thread.thread_id))


@workflow_saves_router.post(
    "/threads/{thread_id}/workflow-saves",
    summary="Propose a Workflow made from entries of the Thread's path",
    status_code=HTTPStatus.CREATED,
    responses=SAVE_RESPONSES,
)
async def save_as_workflow(
    thread_id: str, body: WorkflowSaveBody, request: Request, caller: Caller
) -> SavedWorkflowBody:
    threads = application_resources(request).threads
    thread = await readable_run(
        caller.accounts, threads, caller.principal, ThreadId.parse(thread_id)
    )
    await caller.require(Action.PROPOSE_CHANGE, thread.project_id)
    saved = await threads.workflow_saving.save_as_workflow(
        thread.thread_id,
        saved_at=body.saved_at,
        picks=[
            WorkflowPick(entry_number=pick.entry, key=pick.key, start=StepStart(pick.start))
            for pick in body.steps
        ],
        name=body.name,
        description=body.description,
        actor=caller.principal.user_id,
    )
    return SavedWorkflowBody.of(saved)
