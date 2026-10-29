"""A change set as an agent reads it (`read_change_set`, mcp-endpoint.md, Change sets): the
header, the review state and one page of review units, compact and within a character
budget. Pure: the tool gathers the reads, this shapes them.

The header always comes; review units follow in the order the review page shows them,
until the next would pass the budget (the first always comes). Long texts are cut to
excerpts, so a read never puts more into an agent's context than the caller allowed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.api.mcp.tool_framework import McpToolSchema
from dmw.content.public.project import ListedTripleDiff
from dmw.kernel.checks import CheckStatus

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.project import ItemDiff
    from dmw.content.public.reviews import (
        Comment,
        ConflictCheckRun,
        Discussion,
        MergeBlocks,
        ReviewUnit,
        ReviewView,
    )
    from dmw.content.public.services import CandidateListing, UnitsAndMarks


DESCRIPTION_EXCERPT_CHARACTERS: Final = 2000
TEXT_EXCERPT_CHARACTERS: Final = 500
LISTED_COMMENTS: Final = 20
LISTED_CONFLICT_FINDINGS: Final = 10
LISTED_CANDIDATES: Final = 20
LISTED_VIOLATIONS: Final = 20


class HistoryEntry(McpToolSchema):
    event: str
    actor: str
    at: str
    reason: str


class ItemChange(McpToolSchema):
    kind: str
    item_id: str
    name: str
    change: str
    old: str | None
    new: str | None
    added_triples: int | None
    removed_triples: int | None
    changed_fields: list[str]
    """For definitions and questions: the top-level fields that differ."""


class NotPassedCheck(McpToolSchema):
    check_id: str
    kind: str
    status: str
    title: str | None
    """The question a competency question asks, or the shapes item's or test data's name."""
    summary: str
    finding_count: int
    first_finding: str | None


class CheckSummary(McpToolSchema):
    status: str
    check_run_id: str
    results_by_status: dict[str, int]
    not_passed: list[NotPassedCheck]
    """Every result that did not pass, with its first finding."""


class ConflictLine(McpToolSchema):
    level: str
    kind: str
    item_id: str | None
    term: str | None
    message: str | None


class ConflictSummary(McpToolSchema):
    counts: dict[str, int]
    findings: list[ConflictLine]
    """The first findings, most severe first; `counts` are complete."""


class DecisionLine(McpToolSchema):
    kind: str
    reviewer: str
    reviewed_head: str
    comment: str
    at: str


class OpenFindingsSummary(McpToolSchema):
    any: bool
    check_run_missing: bool
    failing_check_ids: list[str]
    conflict_finding_count: int
    open_candidate_count: int


class ViolationLine(McpToolSchema):
    check_id: str
    focus: str | None
    rule: str | None
    message: str


class MergeBlocksSummary(McpToolSchema):
    """What no acknowledgement merges (reviews.md R-3): the change set is revised first."""

    blocked: bool
    inconsistency_check_ids: list[str]
    introduced_violations: list[ViolationLine]
    """Shapes violations the change brings that its base does not have; at most
    `LISTED_VIOLATIONS`, `introduced_count` counts them all."""
    introduced_count: int
    pre_existing_count: int
    """Violations the base already has: they do not block."""
    uncompared_check_ids: list[str]
    """Checks that list only part of their violations: not compared with the base."""


class CandidateLine(McpToolSchema):
    candidate_id: str
    term: str
    target: str
    state: str
    score: float
    needs_resolution: bool


class CommentLine(McpToolSchema):
    comment_id: str
    author: str
    at: str
    subject: str
    """`<kind>:<value>`: the change set, an item, a term or a Thread entry."""
    body: str
    in_this_review: bool


class IssueLine(McpToolSchema):
    issue_id: str
    title: str
    state: str
    subject: str


class DiscussionSummary(McpToolSchema):
    comments: list[CommentLine]
    """The newest comments, oldest first."""
    comment_total: int
    issues: list[IssueLine]


class MarkLine(McpToolSchema):
    reviewer: str
    verdict: str
    current: bool
    """It counts at this head: made here, or the unit did not change since."""
    note: str | None


class UnitCard(McpToolSchema):
    key: str
    kind: str
    change: str | None
    term: str | None
    items: list[str]
    """Item IDs of the touched items whose curators decide the unit."""
    added_count: int
    removed_count: int
    added: list[str]
    removed: list[str]
    """N-Triples, at most `triples_per_unit` each; the counts are complete."""
    marks: list[MarkLine]


class ChangeSetDigest(McpToolSchema):
    change_set_id: str
    title: str
    description: str
    description_truncated: bool
    state: str
    base: str
    head: str
    opened_by: str
    opened_at: str
    opened_here: bool
    """This Thread opened it, so `propose_change_set` may add commits and
    `resubmit_change_set` may resubmit it."""
    history: list[HistoryEntry]
    items: list[ItemChange]
    checks: CheckSummary | None
    conflicts: ConflictSummary | None
    decisions: list[DecisionLine]
    """Each reviewer's newest decision, newest first."""
    open_findings: OpenFindingsSummary
    merge_blocks: MergeBlocksSummary | None
    candidates: list[CandidateLine]
    discussion: DiscussionSummary
    total_units: int
    units: list[UnitCard]
    next_offset: int | None
    """Pass as `offset` for the next page of units; `None` after the last."""
    cut_by_budget: bool


@dataclass(frozen=True, slots=True)
class DigestPage:
    offset: int
    limit: int
    triples_per_unit: int
    maximum_characters: int


@dataclass(frozen=True, slots=True)
class ChangeSetReads:
    review: ReviewView
    units: UnitsAndMarks
    candidates: CandidateListing
    discussion: Discussion
    opened_here: bool


def change_set_digest(reads: ChangeSetReads, page: DigestPage) -> ChangeSetDigest:
    view = reads.review.change_set
    record = view.record
    notes = {comment.comment_id: comment.body for comment in reads.discussion.comments}
    header = ChangeSetDigest(
        change_set_id=str(record.change_set_id),
        title=record.title,
        description=excerpt(record.description, DESCRIPTION_EXCERPT_CHARACTERS),
        description_truncated=len(record.description) > DESCRIPTION_EXCERPT_CHARACTERS,
        state=record.state.value,
        base=str(view.diff.base),
        head=str(view.diff.head),
        opened_by=str(record.opened_by),
        opened_at=record.opened_at.isoformat(),
        opened_here=reads.opened_here,
        history=[
            HistoryEntry(
                event=entry.event.value,
                actor=str(entry.actor),
                at=entry.at.isoformat(),
                reason=excerpt(entry.reason, TEXT_EXCERPT_CHARACTERS),
            )
            for entry in record.history
        ],
        items=[_item_change(item) for item in view.diff.items],
        checks=_checks(reads.review),
        conflicts=_conflicts(reads.review.conflict_check),
        decisions=[
            DecisionLine(
                kind=decision.kind.value,
                reviewer=str(decision.reviewer),
                reviewed_head=str(decision.reviewed_head),
                comment=excerpt(decision.comment, TEXT_EXCERPT_CHARACTERS),
                at=decision.at.isoformat(),
            )
            for decision in reads.review.summary.latest_by_reviewer
        ],
        open_findings=OpenFindingsSummary(
            any=reads.review.open_findings.any,
            check_run_missing=reads.review.open_findings.check_run_missing,
            failing_check_ids=list(reads.review.open_findings.failing_check_ids),
            conflict_finding_count=reads.review.open_findings.conflict_finding_count,
            open_candidate_count=reads.review.open_findings.open_candidate_count,
        ),
        merge_blocks=_merge_blocks(reads.review.merge_blocks),
        candidates=[
            CandidateLine(
                candidate_id=str(view.candidate.candidate_id),
                term=view.candidate.term,
                target=view.candidate.target,
                state=view.candidate.state.value,
                score=view.candidate.scores.total,
                needs_resolution=view.needs_resolution,
            )
            for view in reads.candidates.candidates[:LISTED_CANDIDATES]
        ],
        discussion=_discussion(reads.discussion, str(record.change_set_id)),
        total_units=len(reads.units.units),
        units=[],
        next_offset=None,
        cut_by_budget=False,
    )
    marks_by_unit: dict[str, list[MarkLine]] = {}
    for mark_view in reads.units.marks:
        mark = mark_view.mark
        if mark.verdict is None:
            continue
        note = notes.get(mark.comment_id) if mark.comment_id is not None else None
        marks_by_unit.setdefault(mark.unit_key, []).append(
            MarkLine(
                reviewer=str(mark.reviewer),
                verdict=mark.verdict.value,
                current=mark_view.current,
                note=excerpt(note, TEXT_EXCERPT_CHARACTERS) if note is not None else None,
            )
        )
    window = reads.units.units[page.offset : page.offset + page.limit]
    cards = _fitting(
        [_unit_card(unit, marks_by_unit.get(unit.key, []), page) for unit in window],
        page.maximum_characters - len(header.model_dump_json()),
    )
    end = page.offset + len(cards)
    return header.model_copy(
        update={
            "units": cards,
            "next_offset": end if end < len(reads.units.units) else None,
            "cut_by_budget": len(cards) < len(window),
        }
    )


def excerpt(text: str, maximum: int) -> str:
    return text if len(text) <= maximum else text[: maximum - 1] + "…"


def _fitting(cards: Sequence[UnitCard], room: int) -> list[UnitCard]:
    fitting: list[UnitCard] = []
    used = 0
    for card in cards:
        size = len(card.model_dump_json())
        if fitting and used + size > room:
            break
        fitting.append(card)
        used += size
    return fitting


def _item_change(item: ItemDiff) -> ItemChange:
    content = item.content
    triples = content if isinstance(content, ListedTripleDiff) else None
    return ItemChange(
        kind=item.kind.value,
        item_id=str(item.item_id),
        name=item.name,
        change=item.change.value,
        old=str(item.old) if item.old is not None else None,
        new=str(item.new) if item.new is not None else None,
        added_triples=triples.added_count if triples is not None else None,
        removed_triples=triples.removed_count if triples is not None else None,
        changed_fields=[]
        if isinstance(content, ListedTripleDiff)
        else list(content.changed_fields),
    )


def _checks(review: ReviewView) -> CheckSummary | None:
    run = review.change_set.check_run
    if run is None:
        return None
    by_status: dict[str, int] = {}
    for result in run.results:
        by_status[result.status.value] = by_status.get(result.status.value, 0) + 1
    return CheckSummary(
        status=run.status.value,
        check_run_id=str(run.check_run_id),
        results_by_status=by_status,
        not_passed=[
            NotPassedCheck(
                check_id=result.check_id,
                kind=result.kind.value,
                status=result.status.value,
                title=(
                    excerpt(result.title, TEXT_EXCERPT_CHARACTERS)
                    if result.title is not None
                    else None
                ),
                summary=excerpt(result.summary, TEXT_EXCERPT_CHARACTERS),
                finding_count=result.finding_count,
                first_finding=(
                    excerpt(result.findings[0].message, TEXT_EXCERPT_CHARACTERS)
                    if result.findings
                    else None
                ),
            )
            for result in run.results
            if result.status is not CheckStatus.PASSED
        ],
    )


def _conflicts(run: ConflictCheckRun | None) -> ConflictSummary | None:
    if run is None:
        return None
    outcome = run.outcome
    return ConflictSummary(
        counts={level.value: count for level, count in outcome.counts.items()},
        findings=[
            ConflictLine(
                level=finding.level.value,
                kind=finding.kind.value,
                item_id=str(finding.item.item_id) if finding.item is not None else None,
                term=finding.term,
                message=(
                    excerpt(finding.message, TEXT_EXCERPT_CHARACTERS) if finding.message else None
                ),
            )
            for finding in outcome.findings[:LISTED_CONFLICT_FINDINGS]
        ],
    )


def _discussion(discussion: Discussion, change_set_id: str) -> DiscussionSummary:
    newest = discussion.comments[-LISTED_COMMENTS:]
    return DiscussionSummary(
        comments=[_comment(comment, change_set_id) for comment in newest],
        comment_total=len(discussion.comments),
        issues=[
            IssueLine(
                issue_id=str(issue.issue_id),
                title=issue.title,
                state=issue.state.value,
                subject=f"{issue.subject.kind.value}:{issue.subject.value}",
            )
            for issue in discussion.issues
        ],
    )


def _comment(comment: Comment, change_set_id: str) -> CommentLine:
    return CommentLine(
        comment_id=str(comment.comment_id),
        author=str(comment.author),
        at=comment.at.isoformat(),
        subject=f"{comment.subject.kind.value}:{comment.subject.value}",
        body=excerpt(comment.body, TEXT_EXCERPT_CHARACTERS),
        in_this_review=str(comment.change_set_id) == change_set_id,
    )


def _unit_card(unit: ReviewUnit, marks: list[MarkLine], page: DigestPage) -> UnitCard:
    return UnitCard(
        key=unit.key,
        kind=unit.kind.value,
        change=unit.change.value if unit.change is not None else None,
        term=unit.term,
        items=[str(item.item_id) for item in unit.items],
        added_count=unit.added_count,
        removed_count=unit.removed_count,
        added=list(unit.added_triples[: page.triples_per_unit]),
        removed=list(unit.removed_triples[: page.triples_per_unit]),
        marks=marks,
    )


def _merge_blocks(blocks: MergeBlocks | None) -> MergeBlocksSummary | None:
    if blocks is None:
        return None
    violations = blocks.shape_violations
    return MergeBlocksSummary(
        blocked=blocks.any,
        inconsistency_check_ids=list(blocks.inconsistency_check_ids),
        introduced_violations=[
            ViolationLine(
                check_id=violation.check_id,
                focus=violation.finding.focus,
                rule=violation.finding.rule,
                message=excerpt(violation.finding.message, TEXT_EXCERPT_CHARACTERS),
            )
            for violation in violations.introduced[:LISTED_VIOLATIONS]
        ],
        introduced_count=len(violations.introduced) + violations.unlisted_introduced,
        uncompared_check_ids=list(violations.uncompared_check_ids),
        pre_existing_count=len(violations.pre_existing),
    )
