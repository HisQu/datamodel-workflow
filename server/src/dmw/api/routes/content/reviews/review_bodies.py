"""Request and response bodies of reviews: decisions, the review state and the review list
(docs/components/reviews.md); the conflict check's are in `conflict_check_bodies.py`."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.api.routes.content.change_sets.change_set_bodies import (
    ChangeSetBody,
    ChangeSetViewBody,
)
from dmw.api.routes.content.project_content.ontology_bodies import LicencePermissionBody
from dmw.api.routes.content.reviews.conflict_check_bodies import ConflictCheckBody
from dmw.api.routes.content.reviews.imported_review_bodies import ImportedReviewBody
from dmw.api.routes.content.reviews.merge_block_bodies import MergeBlocksBody
from dmw.api.routes.content.reviews.review_subject_bodies import ReviewSubjectBody
from dmw.content.public.project import CheckRunId, ProjectItemKind
from dmw.content.public.reviews import (
    AcknowledgementRequest,
    ConflictCheckId,
    ConflictLevel,
    NextStep,
    ReleaseNote,
    ReviewAction,
    ReviewDecisionKind,
    VersionBump,
    merge_approvals,
    open_decisions,
)
from dmw.content.public.services import NO_MAINTAINED_BLOCKS
from dmw.kernel.checks import CheckStatus
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.api.maintained_rebuild_bodies import MaintainedRebuildBody
    from dmw.content.public.project import ItemLocation
    from dmw.content.public.reviews import (
        ChangedUpstreamItem,
        DependentFinding,
        ModuleUpdate,
        OpenFindings,
        ReviewDecision,
        ReviewListEntry,
        ReviewView,
    )
    from dmw.content.public.services import (
        MaintainedBlocks,
        MaintainOffer,
        ViewBlock,
        ViewUpdate,
    )
    from dmw.kernel.ids import ProjectId

MAXIMUM_NOTE_CHARACTERS = 2000


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class DecisionRequestBody(_Body):
    kind: Literal["approve", "request_changes", "scrap"]
    reviewed_head: str = Field(description="The head the curator saw; anything newer is stale.")
    comment: str = Field(
        default="", description="Markdown; required to request changes or to scrap."
    )


class AcknowledgementBody(_Body):
    check_run_id: str | None = Field(description="The latest check run the curator saw.")
    conflict_check_id: str | None = Field(description="The latest conflict check they saw.")
    note: str = Field(min_length=1, max_length=MAXIMUM_NOTE_CHARACTERS)
    replays_recorded_history: bool = Field(
        default=False,
        description="A seed's replay of a merge its history records (ADR-0027): shapes "
        "violations are acknowledged as that merge accepted them. Needs `manage_accounts`.",
    )

    def to_request(self) -> AcknowledgementRequest:
        return AcknowledgementRequest(
            check_run_id=CheckRunId.parse(self.check_run_id) if self.check_run_id else None,
            conflict_check_id=(
                ConflictCheckId.parse(self.conflict_check_id) if self.conflict_check_id else None
            ),
            note=self.note,
            replays_recorded_history=self.replays_recorded_history,
        )


class MergeRequestBody(_Body):
    reviewed_head: str = Field(description="The head the curator saw; anything newer is stale.")
    reason: str = Field(
        min_length=1,
        max_length=MAXIMUM_NOTE_CHARACTERS,
        description=(
            "Why, in the curator's words; required and not blank (FR-VERSION-3). Who approved "
            "the merged head is recorded apart (`merge_approvers`)."
        ),
    )
    acknowledgement: AcknowledgementBody | None = Field(
        default=None,
        description="Required when checks fail, did not run, or conflicts were found (R-3).",
    )
    release_note: str = Field(
        default="",
        max_length=MAXIMUM_NOTE_CHARACTERS,
        description="The change line the version labels show (ADR-0033 D3).",
    )
    version_bump: VersionBump | None = Field(
        default=None,
        description=(
            "How big the change is for the project content as a whole: major, minor or "
            "patch. Without it, DMW's proposal (`version-plan`) stands."
        ),
    )
    item_bumps: dict[str, VersionBump] = Field(
        default_factory=dict,
        description=(
            "By item ID, the bump confirmed for each modified item (ADR-0033 D3). "
            "An item left out gets DMW's proposal; only modified items may "
            "be named."
        ),
    )

    def release(self) -> ReleaseNote | None:
        if not self.release_note.strip() and self.version_bump is None and not self.item_bumps:
            return None
        return ReleaseNote(
            note=self.release_note.strip(),
            version_bump=self.version_bump,
            item_bumps={ItemId.parse(item_id): bump for item_id, bump in self.item_bumps.items()},
        )


class ItemLocationBody(_Body):
    kind: ProjectItemKind
    item_id: str

    @classmethod
    def of(cls, item: ItemLocation) -> Self:
        return cls(kind=item.kind, item_id=str(item.item_id))


def _locations(items: frozenset[ItemLocation]) -> list[ItemLocationBody]:
    return [
        ItemLocationBody.of(item)
        for item in sorted(items, key=lambda item: (item.kind.value, str(item.item_id)))
    ]


class OpenFindingsBody(_Body):
    check_run_missing: bool
    failing_check_ids: list[str]
    not_runnable_check_ids: list[str]
    conflict_check_missing: bool
    conflict_finding_count: int
    open_candidate_count: int = Field(
        default=0, description="Open possible duplicates at or above the review threshold."
    )
    unchecked_question_ids: list[str] = Field(default_factory=list)
    needs_acknowledgement: bool

    @classmethod
    def of(cls, findings: OpenFindings) -> Self:
        return cls(
            check_run_missing=findings.check_run_missing,
            failing_check_ids=list(findings.failing_check_ids),
            not_runnable_check_ids=list(findings.not_runnable_check_ids),
            conflict_check_missing=findings.conflict_check_missing,
            conflict_finding_count=findings.conflict_finding_count,
            open_candidate_count=findings.open_candidate_count,
            unchecked_question_ids=list(findings.unchecked_question_ids),
            needs_acknowledgement=findings.any,
        )


class AcknowledgementRecordBody(_Body):
    check_run_id: str | None
    conflict_check_id: str | None
    note: str
    open_findings: OpenFindingsBody


class DecisionBody(_Body):
    decision_id: str
    kind: ReviewDecisionKind
    reviewer: str
    reviewed_head: str
    outdated: bool = Field(description="True if the change set has another head now.")
    covered_items: list[ItemLocationBody]
    reviewer_grants: list[str] = Field(
        description=(
            "What let the reviewer decide then: curator assignment IDs, or `group:<group id>:"
            "<item kind>` for a group's curation; see the project's permission history."
        )
    )
    comment: str
    acknowledgement: AcknowledgementRecordBody | None
    release_note: str = Field(default="", description="For a merge: its release note.")
    version_bump: VersionBump | None = None
    item_bumps: dict[str, VersionBump] = Field(
        default_factory=dict, description="For a merge: the bump confirmed per item."
    )
    merge_approvers: list[str] | None = Field(
        default=None,
        description=(
            "For a merge: who approved exactly the merged head before it, in order; empty when "
            "nobody did and the merge was the merging curator's only approval. Null for other "
            "decisions."
        ),
    )
    at: datetime

    @classmethod
    def of(cls, decision: ReviewDecision, head: str, decisions: Sequence[ReviewDecision]) -> Self:
        acknowledgement = decision.acknowledgement
        return cls(
            decision_id=str(decision.decision_id),
            kind=decision.kind,
            reviewer=str(decision.reviewer),
            reviewed_head=str(decision.reviewed_head),
            outdated=str(decision.reviewed_head) != head,
            covered_items=_locations(decision.covered_items),
            reviewer_grants=list(decision.reviewer_grants),
            comment=decision.comment,
            release_note=decision.release.note if decision.release is not None else "",
            version_bump=decision.release.version_bump if decision.release is not None else None,
            item_bumps=(
                {str(item_id): bump for item_id, bump in decision.release.item_bumps.items()}
                if decision.release is not None
                else {}
            ),
            merge_approvers=(
                [str(approval.reviewer) for approval in merge_approvals(decision, decisions)]
                if decision.kind is ReviewDecisionKind.MERGE
                else None
            ),
            acknowledgement=(
                None
                if acknowledgement is None
                else AcknowledgementRecordBody(
                    check_run_id=(
                        str(acknowledgement.check_run_id)
                        if acknowledgement.check_run_id is not None
                        else None
                    ),
                    conflict_check_id=(
                        str(acknowledgement.conflict_check_id)
                        if acknowledgement.conflict_check_id is not None
                        else None
                    ),
                    note=acknowledgement.note,
                    open_findings=OpenFindingsBody.of(acknowledgement.open_findings),
                )
            ),
            at=decision.at,
        )


class ItemCoverageBody(_Body):
    item: ItemLocationBody
    approved_by: list[str]


class ReviewSummaryBody(_Body):
    coverage: list[ItemCoverageBody]
    uncovered: list[ItemLocationBody]
    caller_curates: list[ItemLocationBody] = Field(
        description="The touched items the caller curates: what they may decide on and mark."
    )
    caller_covered: list[ItemLocationBody] = Field(
        description="What the caller's approval counts for: without their own executable "
        "items where four eyes apply (R-2)."
    )
    caller_can_merge: bool
    caller_own_work: list[ItemLocationBody] = Field(
        description="The touched items the caller decides as their own change without "
        "curating them: the project's rule for each item's class lets them merge it "
        "(ADR-0028 amendment of 14 Dec). Their merge counts it; no approval or mark does."
    )


class ModuleUpdateBody(_Body):
    module: str = Field(description="The ontology module item's ID.")
    name: str
    item_version: str | None = Field(
        description="The module item's version at the head (<item id>@<blob>); null for none."
    )
    repository: str = Field(description="Scheme, host and path only.")
    old_ref: str | None = Field(description="The branch or tag the pin followed before.")
    ref: str | None = Field(description="The branch or tag the pin follows.")
    old_commit: str | None = Field(description="Null: the module is pinned for the first time.")
    new_commit: str
    old_release: str | None = Field(description="The base file's owl:versionInfo, if one.")
    new_release: str | None = Field(description="The head file's owl:versionInfo, if one.")
    old_licence: str | None = Field(description="The pin's licence before; null for none.")
    licence: str | None = Field(
        description="The pin's licence after: an import takes the one its files declare."
    )

    @classmethod
    def of(cls, update: ModuleUpdate) -> Self:
        return cls(
            module=update.module,
            name=update.name,
            item_version=update.item_version,
            repository=update.repository,
            old_ref=update.old_ref,
            ref=update.ref,
            old_commit=update.old_commit,
            new_commit=update.new_commit,
            old_release=update.old_release,
            new_release=update.new_release,
            old_licence=update.old_licence,
            licence=update.licence,
        )


class UpstreamChangeBody(_Body):
    """A pinned item the change set changes away from its upstream file."""

    module: str = Field(description="The pinned item's ID.")
    name: str
    licence: str | None = Field(description="The pin's licence; null for none recorded.")
    shareable: bool = Field(
        description="Whether a publication may carry it changed: its licence allows "
        "derivatives, or the licensor gave permission (permission)."
    )
    permission: LicencePermissionBody | None

    @classmethod
    def of(cls, change: ChangedUpstreamItem) -> Self:
        pin = change.pin
        return cls(
            module=pin.module,
            name=change.name,
            licence=pin.licence,
            shareable=change.shareable,
            permission=None if pin.permission is None else LicencePermissionBody.of(pin.permission),
        )


class OpenDecisionsBody(_Body):
    """What merge admission leaves the caller to do next at this head (module B's step; the
    web says it, never works it out again)."""

    next_step: NextStep
    approval_items: list[ItemLocationBody] = Field(
        description="Items that still need another curator's approval once the caller merges."
    )


class ReviewViewBody(_Body):
    proposer_name: str | None = Field(
        default=None,
        description="The proposer's account display name, even outside project membership.",
    )
    review: ChangeSetViewBody
    conflict_check: ConflictCheckBody | None
    decisions: list[DecisionBody] = Field(description="Newest first.")
    summary: ReviewSummaryBody
    open_findings: OpenFindingsBody
    historical_review: ImportedReviewBody | None = None
    review_subject: ReviewSubjectBody | None = None
    """Where the review is answered; absent until a Thread step reviews it (ADR-0026-D3)."""
    maximum_comment_characters: int = Field(
        description="The longest comment or reason a decision takes, in characters."
    )
    merge_blocks: MergeBlocksBody | None = Field(
        description="What blocks a merge of the head; null when the reader asked without."
    )
    actions: list[ReviewAction] = Field(description="What the caller may do now, and why not.")
    open_decisions: OpenDecisionsBody
    module_updates: list[ModuleUpdateBody] = Field(
        default_factory=list,
        description="The upstream modules this change moves to another file (an import), "
        "with commits and releases before and after; empty for any other change.",
    )
    upstream_changes: list[UpstreamChangeBody] = Field(
        default_factory=list,
        description="The pinned items this change changes away from their upstream file.",
    )

    @classmethod
    def of(  # noqa: PLR0913 - the review's parts, each keyword-only and owned elsewhere
        cls,
        view: ReviewView,
        *,
        actions: list[ReviewAction],
        historical_review: ImportedReviewBody | None = None,
        proposer_name: str | None = None,
        maintained: MaintainedBlocks = NO_MAINTAINED_BLOCKS,
        rebuild: MaintainedRebuildBody | None = None,
        document_view: Sequence[ViewBlock] = (),
        view_update: ViewUpdate | None = None,
        dependents: Sequence[DependentFinding] = (),
        maintain_offers: Sequence[MaintainOffer] = (),
        module_updates: Sequence[ModuleUpdate] = (),
        upstream_changes: Sequence[ChangedUpstreamItem] = (),
    ) -> Self:
        """`maintained`: what blocks the merge for items the change keeps up to date (ADR-0044),
        shown with the other merge blocks, and `rebuild`, module C's rebuild of them;
        `document_view`, the terms the bound document view would lose (DV-3), and `view_update`,
        the update of the view that keeps it whole in the same change set (#283);
        `maintain_offers`, what it could keep up to date from now on."""
        head = str(view.change_set.diff.head)
        summary = view.summary
        blocks = (
            MergeBlocksBody.of(view.merge_blocks, maintained, rebuild, document_view, view_update)
            if view.merge_blocks is not None
            else None
        )
        decisions = open_decisions(
            summary, view.open_findings, blocked=blocks is not None and blocks.blocked
        )
        return cls(
            actions=actions,
            proposer_name=proposer_name,
            historical_review=historical_review,
            review=ChangeSetViewBody.of(view.change_set),
            conflict_check=(
                ConflictCheckBody.of(view.conflict_check, dependents, maintain_offers)
                if view.conflict_check is not None
                else None
            ),
            decisions=[
                DecisionBody.of(decision, head, view.decisions) for decision in view.decisions
            ],
            summary=ReviewSummaryBody(
                coverage=[
                    ItemCoverageBody(
                        item=ItemLocationBody.of(coverage.item),
                        approved_by=[str(user) for user in coverage.approved_by],
                    )
                    for coverage in summary.coverage
                ],
                uncovered=[ItemLocationBody.of(item) for item in summary.uncovered],
                caller_curates=_locations(summary.caller_curates),
                caller_covered=_locations(summary.caller_covered),
                caller_can_merge=summary.caller_can_merge,
                caller_own_work=_locations(summary.caller_own_work),
            ),
            open_findings=OpenFindingsBody.of(view.open_findings),
            review_subject=ReviewSubjectBody.of(view.subject),
            maximum_comment_characters=view.maximum_comment_characters,
            merge_blocks=blocks,
            open_decisions=OpenDecisionsBody(
                next_step=decisions.next_step,
                approval_items=[ItemLocationBody.of(item) for item in decisions.approval_items],
            ),
            module_updates=[ModuleUpdateBody.of(update) for update in module_updates],
            upstream_changes=[UpstreamChangeBody.of(change) for change in upstream_changes],
        )


class ReviewListEntryBody(_Body):
    change_set: ChangeSetBody
    head: str
    touched_count: int
    uncovered_count: int
    check_status: CheckStatus | None
    process_graph_not_checked: bool = Field(
        description="Whether the head's check run left the process graph out; its status covers "
        "only what ran."
    )
    conflict_counts: dict[ConflictLevel, int] | None
    caller_approved_head: bool
    last_decision_at: datetime | None
    review_subject: ReviewSubjectBody | None = None
    """Where the review is answered; absent until a Thread step reviews it (ADR-0026-D3)."""

    @classmethod
    def of(cls, entry: ReviewListEntry, project_id: ProjectId) -> Self:
        counts = entry.conflict_counts
        return cls(
            change_set=ChangeSetBody.of(entry.record, project_id),
            head=str(entry.head),
            touched_count=entry.touched_count,
            uncovered_count=entry.uncovered_count,
            check_status=entry.check_status,
            process_graph_not_checked=entry.process_graph_not_checked,
            conflict_counts=(
                {level: counts.get(level, 0) for level in ConflictLevel}
                if counts is not None
                else None
            ),
            caller_approved_head=entry.caller_approved_head,
            last_decision_at=entry.last_decision_at,
            review_subject=ReviewSubjectBody.of(entry.subject),
        )
