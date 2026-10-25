"""Batch imports need server-side original-ID checks across pending and merged items."""

from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.routes.content.change_sets.change_set_bodies import ChangeSetViewBody
from dmw.api.routes.content.change_sets.change_sets import CHANGE_SET_WRITE_RESPONSES
from dmw.api.routes.content.dependencies import Caller
from dmw.kernel.ids import ProjectId


class QuestionImportBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    csv: str = Field(min_length=1, max_length=5_000_000)
    export_date: date


question_imports_router = APIRouter(tags=["change sets"])


@question_imports_router.post(
    "/projects/{project_id}/content/competency-question-imports",
    summary="Propose a CQ Manager CSV import for curator review; null if already imported",
    responses=CHANGE_SET_WRITE_RESPONSES,
)
async def import_questions(
    project_id: str, body: QuestionImportBody, caller: Caller
) -> ChangeSetViewBody | None:
    project = ProjectId.parse(project_id)
    await caller.require(Action.PROPOSE_CHANGE, project)
    view = await caller.content.project_change_sets.propose_question_import(
        project_id=project,
        actor=caller.principal.user_id,
        csv=body.csv,
        export_date=body.export_date,
    )
    return ChangeSetViewBody.of(view) if view is not None else None
