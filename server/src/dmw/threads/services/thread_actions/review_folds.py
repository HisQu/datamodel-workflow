"""A curator folds competency questions while a Thread's `review_change_set` step waits
(D6 fold; Johannes, 2026-11-03: "Consolidate in DMWs review for now").

`ChangeSetReviewAnswers.fold_subject` finds the waiting step and holds its Thread's lock;
this admits the curator and has module B fold. B's commit records the fold, with its author
and a message naming the questions, so the Run gets no entry of its own. The step keeps
waiting, for answers on the new head.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.project import ItemLocation, ProjectItemKind
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.content.public.project import ChangeSetView, QuestionFold
    from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId
    from dmw.threads.ports import ChangeSetCuration
    from dmw.threads.services.dependencies import ServiceContext


async def fold_in_review(  # noqa: PLR0913 - one fold, by keyword
    context: ServiceContext,
    curation: ChangeSetCuration | None,
    project_id: ProjectId,
    change_set_id: ChangeSetId,
    *,
    fold: QuestionFold,
    reviewed_head: GitObjectId,
    comment: str | None,
    client_key: str,
    actor: UserId,
) -> ChangeSetView:
    """For a curator of every question kept or folded; their texts are screened first."""
    for field, text in (("question", fold.question), ("comment", comment)):
        if text:
            context.screening.reject_secrets(text, field=field)
    if curation is None:
        raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Curation answers are not connected.")
    questions = frozenset(
        ItemLocation(ProjectItemKind.COMPETENCY_QUESTION, item_id)
        for item_id in (fold.keep, *fold.fold)
    )
    # A fold revises what a send-back would ask to revise: A's coverage for that decision.
    standing = await curation.standing(
        project_id,
        actor,
        tuple(questions),
        ReviewDecisionKind.REQUEST_CHANGES,
        change_set_id=change_set_id,
    )
    if standing.covered_items != questions:
        raise DmwError(
            ErrorCode.PERMISSION_DENIED,
            "You may fold only questions you curate, every one of them.",
            details={"action": "review_change", "resource_kind": "item"},
        )
    return await context.content.project_change_sets.fold_questions(
        change_set_id,
        fold=fold,
        reviewed_head=reviewed_head,
        actor=actor,
        comment=comment,
        client_key=client_key,
    )
