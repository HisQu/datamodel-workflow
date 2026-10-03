"""Deterministic question and plan changes, with recorded reasons kept separate."""

from typing import Literal

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.datamodel.design.proposals import (
    CQProposal,
    AnnotationAccounting,
    PlanProposal,
    ProposedQuestion,
)


class RevisionReason(FrozenModel):
    """An actual human action; generated question rationale is never this reason."""

    step_id: str
    actor_id: str
    reason: str


class QuestionChange(FrozenModel):
    question_id: str
    kind: Literal["added", "revised", "dropped"]
    before: ProposedQuestion | None
    after: ProposedQuestion | None


class RevisionInstruction(FrozenModel):
    """Frozen request context, without inferring a reason for individual changes."""

    intent: str
    correction: str | None


class ProposalDiff(FrozenModel):
    before: ArtifactRef
    after: ArtifactRef
    changes: tuple[QuestionChange, ...]
    reason: RevisionReason | None
    instruction: RevisionInstruction | None = None
    before_summary: str | None
    after_summary: str | None
    before_unresolved: tuple[str, ...]
    after_unresolved: tuple[str, ...]
    before_annotation_accounting: tuple[AnnotationAccounting, ...]
    after_annotation_accounting: tuple[AnnotationAccounting, ...]
    authority: Literal["draft_comparison"] = "draft_comparison"


def proposal_diff(
    before_ref: ArtifactRef,
    before: CQProposal | PlanProposal,
    after_ref: ArtifactRef,
    after: CQProposal | PlanProposal,
    reason: RevisionReason | None = None,
) -> ProposalDiff:
    """Compare stable IDs, preserving exact proposal bytes and unknown rationale."""
    old = {question.id: question for question in before.questions}
    new = {question.id: question for question in after.questions}
    changes = tuple(
        QuestionChange(
            question_id=question_id,
            kind=(
                "added"
                if question_id not in old
                else "dropped"
                if question_id not in new
                else "revised"
            ),
            before=old.get(question_id),
            after=new.get(question_id),
        )
        for question_id in sorted(old.keys() | new.keys())
        if old.get(question_id) != new.get(question_id)
    )
    return ProposalDiff(
        before=before_ref,
        after=after_ref,
        changes=changes,
        reason=reason,
        before_summary=before.summary if isinstance(before, PlanProposal) else None,
        after_summary=after.summary if isinstance(after, PlanProposal) else None,
        before_unresolved=before.unresolved,
        after_unresolved=after.unresolved,
        before_annotation_accounting=(
            before.annotation_accounting if isinstance(before, PlanProposal) else ()
        ),
        after_annotation_accounting=(
            after.annotation_accounting if isinstance(after, PlanProposal) else ()
        ),
    )
