"""Request and response bodies of reviews: decisions, the conflict check, the review state
and the review list (docs/components/reviews.md)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.api.routes.content.change_sets.change_set_bodies import ChangeSetBody, ChangeSetViewBody
from dmw.api.routes.content.project_content.ontology_bodies import TermLabelBody
from dmw.api.routes.content.reviews.imported_review_bodies import ImportedReviewBody
from dmw.api.routes.content.reviews.merge_block_bodies import MergeBlocksBody
from dmw.api.routes.content.reviews.review_subject_bodies import ReviewSubjectBody
from dmw.content.public.project import CheckRunId, ProjectItemKind
from dmw.content.public.reviews import (
    AcknowledgementRequest,
    ConflictCheckId,
    ConflictLevel,
    FindingKind,
    ReleaseNote,
    ReviewAction,
    ReviewDecisionKind,
    TermChangeKind,
    VersionBump,
    findings_beside,
    merge_approvers,
)
from dmw.content.public.services import NO_MAINTAINED_BLOCKS
from dmw.kernel.checks import CheckStatus
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.api.maintained_rebuild_bodies import MaintainedRebuildBody
    from dmw.content.public.project import ItemLocation
    from dmw.content.public.reviews import (
        ConflictCheckRun,
        DependentFinding,
        OpenFindings,
        ReviewDecision,
        ReviewListEntry,
        ReviewView,
    )
    from dmw.content.public.services import MaintainedBlocks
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
            "By item ID, the bump confirmed for each modified item (ADR-0033 D3, built "
            "provisionally). An item left out gets DMW's proposal; only modified items may "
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
                [str(user) for user in merge_approvers(decision, decisions)]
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


class FindingItemBody(_Body):
    kind: ProjectItemKind
    item_id: str
    name: str
    reference: str


class ConflictFindingBody(_Body):
    message: str | None = None
    level: ConflictLevel
    kind: FindingKind
    item: FindingItemBody | None
    term: str | None
    term_change_kinds: list[TermChangeKind]
    renamed_to: str | None
    via: str | None = Field(description="For steps and Workflows: the pinned version used.")
    check_id: str | None


class DependentFindingBody(_Body):
    """Work another module keeps that uses a changed term: an accepted result (#247)."""

    level: ConflictLevel
    module: str
    kind: str
    identifier: str = Field(description="The owning module's key: a result's `<thread>#<entry>`.")
    document: str = Field(description="The document version it rests on, which names it.")
    term: str
    term_change_kinds: list[TermChangeKind]
    renamed_to: str | None


class TermChangeBody(_Body):
    iri: str
    kinds: list[TermChangeKind]
    labels: list[TermLabelBody] = Field(description="Each with its language, for the reader's.")
    renamed_to: str | None


class ConflictCheckBody(_Body):
    conflict_check_id: str
    version: str
    base_commit: str
    ran_at: datetime
    rules_version: str
    base_checked: bool = Field(description="Whether regressions against the base were checked.")
    counts: dict[ConflictLevel, int] = Field(
        description="The findings by level as the run stored them, without `dependents`."
    )
    term_changes: list[TermChangeBody]
    findings: list[ConflictFindingBody]
    dependents: list[DependentFindingBody] = Field(
        description="What other modules keep that uses a changed term, read with the review."
    )

    @classmethod
    def of(cls, run: ConflictCheckRun, dependents: Sequence[DependentFinding]) -> Self:
        outcome = run.outcome
        return cls(
            conflict_check_id=str(run.conflict_check_id),
            version=str(run.version),
            base_commit=str(run.base_commit),
            ran_at=run.ran_at,
            rules_version=run.rules.rules_version,
            base_checked=run.base_checked,
            counts={level: outcome.counts.get(level, 0) for level in ConflictLevel},
            term_changes=[
                TermChangeBody(
                    iri=change.iri,
                    kinds=list(change.kinds),
                    labels=[
                        TermLabelBody(text=label.text, language=label.language)
                        for label in change.labels
                    ],
                    renamed_to=change.renamed_to,
                )
                for change in outcome.term_changes
            ],
            findings=[
                ConflictFindingBody(
                    level=finding.level,
                    kind=finding.kind,
                    item=(
                        None
                        if finding.item is None
                        else FindingItemBody(
                            kind=finding.item.kind,
                            item_id=str(finding.item.item_id),
                            name=finding.item.name,
                            reference=str(finding.item.reference),
                        )
                    ),
                    term=finding.term,
                    term_change_kinds=list(finding.term_change_kinds),
                    renamed_to=finding.renamed_to,
                    via=str(finding.via) if finding.via is not None else None,
                    check_id=finding.check_id,
                    message=finding.message,
                )
                for finding in findings_beside(outcome, dependents)
            ],
            dependents=[
                DependentFindingBody(
                    level=finding.level,
                    module=finding.dependent.module,
                    kind=finding.dependent.kind,
                    identifier=finding.dependent.identifier,
                    document=str(finding.dependent.document),
                    term=finding.term,
                    term_change_kinds=list(finding.term_change_kinds),
                    renamed_to=finding.renamed_to,
                )
                for finding in dependents
            ],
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
        dependents: Sequence[DependentFinding] = (),
    ) -> Self:
        """`maintained`: what blocks the merge for items the change keeps up to date (ADR-0044),
        shown with the other merge blocks, and `rebuild`, module C's rebuild of them."""
        head = str(view.change_set.diff.head)
        summary = view.summary
        return cls(
            actions=actions,
            proposer_name=proposer_name,
            historical_review=historical_review,
            review=ChangeSetViewBody.of(view.change_set),
            conflict_check=(
                ConflictCheckBody.of(view.conflict_check, dependents)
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
            ),
            open_findings=OpenFindingsBody.of(view.open_findings),
            review_subject=ReviewSubjectBody.of(view.subject),
            maximum_comment_characters=view.maximum_comment_characters,
            merge_blocks=(
                MergeBlocksBody.of(view.merge_blocks, maintained, rebuild)
                if view.merge_blocks is not None
                else None
            ),
        )


class ReviewListEntryBody(_Body):
    change_set: ChangeSetBody
    head: str
    touched_count: int
    uncovered_count: int
    check_status: CheckStatus | None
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
            conflict_counts=(
                {level: counts.get(level, 0) for level in ConflictLevel}
                if counts is not None
                else None
            ),
            caller_approved_head=entry.caller_approved_head,
            last_decision_at=entry.last_decision_at,
            review_subject=ReviewSubjectBody.of(entry.subject),
        )
