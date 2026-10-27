"""Bodies of the version label routes (ADR-0033, built provisionally, awaiting acceptance)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.content.public.versions import (
    ChangeReason,
    UpdateUnavailable,
    VersionBump,
    WorkflowEdit,
)
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from dmw.content.public.versions import (
        BumpProposal,
        SubjectPlan,
        VersionLabel,
        VersionPlan,
        WorkflowEditChoice,
    )
    from dmw.kernel.ids import CollectionId


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class VersionLabelBody(_Body):
    """One label: exactly one version, shown by name; the reference stays copyable."""

    item_id: str | None = Field(description="None: the project content or corpus as a whole.")
    version: str = Field(description="The semantic version, `major.minor.patch`.")
    reference: str = Field(
        description="The exact version: `<item id>@<blob>`, or `<collection id>@<commit>`."
    )
    change_line: str
    bump: VersionBump | None = Field(description="None for a subject's first label, 1.0.0.")
    reasons: list[ChangeReason]
    confirmed: bool = Field(
        description="True if the person merging confirmed the bump; false for DMW's proposal."
    )
    labelled_at: datetime

    @classmethod
    def of(cls, label: VersionLabel, collection_id: CollectionId) -> Self:
        reference = (
            VersionRef(item_id=label.item_id, version=label.blob)
            if label.item_id is not None and label.blob is not None
            else CollectionVersionRef(collection_id=collection_id, commit=label.commit)
        )
        return cls(
            item_id=str(label.item_id) if label.item_id is not None else None,
            version=str(label.version),
            reference=str(reference),
            change_line=label.change_line,
            bump=label.bump,
            reasons=list(label.reasons),
            confirmed=label.confirmed,
            labelled_at=label.labelled_at,
        )


class LabelledReferenceBody(_Body):
    reference: str
    label: VersionLabelBody | None = Field(description="None where the version has no label.")


class SubjectPlanBody(_Body):
    """ "Draft based on 1.2.0 · proposes 1.3.0 · why" for one subject."""

    item_id: str | None = Field(description="None: the project content as a whole.")
    kind: str | None
    current: str | None = Field(description="None for a new item, which starts at 1.0.0.")
    proposed: str | None
    bump: VersionBump | None = Field(description="None for a new or removed item.")
    versions_by_bump: dict[VersionBump, str] = Field(
        description="What each choice the person merging may make would give; empty for a "
        "new or removed item."
    )
    reasons: list[ChangeReason]
    may_change_method: bool = Field(
        description="Proposed as minor, but major if it changes what the item does."
    )
    removed: bool

    @classmethod
    def of(cls, plan: SubjectPlan) -> Self:
        proposed = plan.proposed
        return cls(
            item_id=str(plan.item_id) if plan.item_id is not None else None,
            kind=plan.kind.value if plan.kind is not None else None,
            current=str(plan.current) if plan.current is not None else None,
            proposed=str(proposed) if proposed is not None else None,
            bump=plan.proposal.bump if plan.proposal is not None else None,
            versions_by_bump=(
                {bump: str(plan.current.after(bump)) for bump in VersionBump}
                if plan.current is not None and plan.proposal is not None
                else {}
            ),
            reasons=list(plan.proposal.reasons) if plan.proposal is not None else [],
            may_change_method=plan.proposal is not None and plan.proposal.may_change_method,
            removed=plan.removed,
        )


class VersionPlanBody(_Body):
    change_set_id: str
    head: str = Field(description="The change set head the plan is for.")
    whole: SubjectPlanBody
    items: list[SubjectPlanBody]

    @classmethod
    def of(cls, plan: VersionPlan) -> Self:
        return cls(
            change_set_id=str(plan.change_set_id),
            head=str(plan.head),
            whole=SubjectPlanBody.of(plan.whole),
            items=[SubjectPlanBody.of(item) for item in plan.items],
        )


class WorkflowEditChoiceBody(_Body):
    """F33's two named actions: "Update <W> to 1.3.0" or "Save as a new Workflow derived
    from <W> 1.2.0", and which is the default."""

    workflow: str
    default: WorkflowEdit
    current: str | None
    updated: str | None
    update_unavailable: UpdateUnavailable | None
    reasons: list[ChangeReason]
    may_change_method: bool

    @classmethod
    def of(cls, workflow: VersionRef, choice: WorkflowEditChoice, proposal: BumpProposal) -> Self:
        return cls(
            workflow=str(workflow),
            default=choice.default,
            current=str(choice.current) if choice.current is not None else None,
            updated=str(choice.updated) if choice.updated is not None else None,
            update_unavailable=choice.update_unavailable,
            reasons=list(proposal.reasons),
            may_change_method=proposal.may_change_method,
        )
