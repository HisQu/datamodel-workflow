"""Folding competency questions in a change set's review (D6 fold; Johannes, 2026-11-03:
"Consolidate in DMWs review for now"). Built provisionally, awaiting acceptance: folded
questions are remembered on the question kept, so a CQ Manager re-import doesn't bring them
back.

The route acts only through module C's step command, the Thread step that decides the change
set (ADR-0026-D6), so it lives with the Thread routes. Reading the change set's project needs
`read_project`; C admits the curator of every question kept or folded.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Final

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.threads.dependencies import THREAD_RESPONSES, Caller
from dmw.content.public.project import QuestionFold
from dmw.kernel.ids import ChangeSetId, ItemId
from dmw.kernel.refs import GitObjectId

MAXIMUM_FOLDED_AT_ONCE: Final = 100

QUESTION_FOLD_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **THREAD_RESPONSES,
    404: problem_response_documentation("`resource_not_found`: the change set."),
    409: problem_response_documentation(
        "`content_version_conflict` (the head moved; read it again) or "
        "`illegal_state_transition` (no review step waits on the change set)."
    ),
    422: problem_response_documentation(
        "`request_validation_failed`, `secret_detected`, or `invalid_value` on `keep`, "
        "`fold` or `question`."
    ),
}


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class QuestionFoldBody(_Body):
    reviewed_head: str = Field(description="The head the curator saw; anything newer is stale.")
    keep: str = Field(description="The question kept: its item ID.")
    fold: list[str] = Field(
        max_length=MAXIMUM_FOLDED_AT_ONCE,
        description="The questions folded into it and removed, by item ID; at least one.",
    )
    question: str | None = Field(
        default=None, description="New words for the kept question; null keeps its own."
    )
    comment: str | None = Field(
        default=None, max_length=2000, description="Why; the fold's commit message says it."
    )
    client_key: str = Field(
        min_length=1,
        max_length=200,
        description="Key of this write, kept with the head it left (`last_keyed_commit`).",
    )

    def to_fold(self) -> QuestionFold:
        return QuestionFold(
            keep=ItemId.parse(self.keep),
            fold=tuple(ItemId.parse(item_id) for item_id in self.fold),
            question=self.question,
        )


class FoldedBody(_Body):
    change_set_id: str
    head: str = Field(description="The change set's new head, which its review now shows.")


review_folds_router = APIRouter(tags=["reviews"])


@review_folds_router.post(
    "/content/change-sets/{change_set_id}/folds",
    summary="Fold competency questions at the reviewed head into one kept question",
    description=(
        "While the change set's review step waits, by a curator of every question named. "
        "The kept question takes the new words, if any, and records the folded ones with "
        "their import provenance, so a CQ Manager re-import doesn't bring them back; they "
        "are removed in one commit at a new head, which is checked again. Built "
        "provisionally, awaiting acceptance."
    ),
    responses=QUESTION_FOLD_RESPONSES,
)
async def fold_questions(
    change_set_id: str, body: QuestionFoldBody, caller: Caller, request: Request
) -> FoldedBody:
    change_set = ChangeSetId.parse(change_set_id)
    content = application_resources(request).content
    _, collection = await content.project_change_sets.project_change_set(change_set)
    await caller.require(Action.READ_PROJECT, collection.project_id)
    view = await caller.threads.change_set_reviews.fold_subject(
        change_set,
        fold=body.to_fold(),
        reviewed_head=GitObjectId.parse(body.reviewed_head),
        comment=body.comment,
        client_key=body.client_key,
        actor=caller.principal.user_id,
    )
    return FoldedBody(change_set_id=str(change_set), head=str(view.diff.head))
