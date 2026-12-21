"""A system change: a change set the installation proposes in a project for what a release
ships, merged through the review's one merge (`ReviewService.merge`) with the standing module
A's composition gives the installation (`SystemMergeStanding`). The merge rules apply to it as
to anyone, and one they refuse raises and stays open with its findings, for its curators.
Where the project's rules withhold the standing (MA-C1), or a person has committed to it, it
stays open for them too. One a later release replaces, the installation withdraws as a
curator scraps a change set, unless a person committed to it meanwhile.

Its callers: the move to the DMW process ontology 1.0.0 (V21) and the DMW library's updates
(ADR-0037 D2 and D3 as amended on 2 Nov). Without the standing, the project's
curators merge it (PRV-162).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.reviews.model import ReviewDecisionKind
from dmw.content.reviews.rules import no_author
from dmw.content.services.change_sets.proposal_retries import ensure_proposal_branch
from dmw.content.services.reviews.merge_acknowledgements import merged_in_git
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from dmw.content.domain.project_items import ChangeSetView
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.reviews.rules import SecondReviewerRequired
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.reviews.reviews import ReviewService
    from dmw.kernel.ids import ChangeSetId, ProjectId, UserId


@dataclass(frozen=True, slots=True)
class SystemMergeStanding:
    """The installation's standing to merge its system change in one project, as module A's
    composition gives it: what the review's merge takes from a curator (reviews.md R-2)."""

    covered_items: frozenset[ItemLocation]
    second_reviewer_required: SecondReviewerRequired


type StandingOf = Callable[
    [ProjectId, Sequence[ItemLocation]], Awaitable[SystemMergeStanding | None]
]
"""The installation's standing for a system change touching these items in one project;
`None` where the project's rules leave its system changes to its curators (MA-C1)."""


@final
class SystemChanges:
    __slots__ = ("_context", "_project_change_sets", "_reviews")

    def __init__(
        self,
        context: ContentContext,
        project_change_sets: ProjectChangeSetService,
        reviews: ReviewService,
    ) -> None:
        self._context = context
        self._project_change_sets = project_change_sets
        self._reviews = reviews

    async def merge(
        self,
        project_id: ProjectId,
        proposed: ChangeSetView,
        *,
        actor: UserId,
        standing: StandingOf,
        reason: str,
    ) -> bool:
        """Merge the system change at the head `proposed` shows, as `actor` with its standing;
        `False`, leaving it open, where the project's rules withhold that standing or a person
        has committed to it: what a person changes is reviewed (ADR-0037 Amendment 3). What
        the review refuses raises, as for anyone."""
        change_set_id = proposed.record.change_set_id
        if await self._project_change_sets.authors(change_set_id) != {actor}:
            return False
        touched = await self._project_change_sets.touched_items(change_set_id)
        granted = await standing(project_id, touched)
        if granted is None:
            return False
        await self._reviews.merge(
            change_set_id,
            reviewed_head=proposed.diff.head,
            covered_items=granted.covered_items,
            acknowledgement=None,
            reason=reason,
            actor=actor,
            second_reviewer_required=granted.second_reviewer_required,
        )
        return True

    async def withdraw(self, change_set_id: ChangeSetId, *, actor: UserId, reason: str) -> bool:
        """Scrap the installation's own system change at its head, as a curator would, with
        `reason`: the decision is recorded and the review requests on it settle. `False`,
        leaving it open, where a person committed to it (the head is read before its authors,
        so a commit after that read moves the head and the scrap is refused as stale) or Git
        merged it before a stop: its record stays open, never scrapped (#324). A pending
        proposal a stop cut before its branch gets the branch at its base first."""
        record, collection = await self._project_change_sets.project_change_set(change_set_id)
        if record.proposal_pending:
            await ensure_proposal_branch(self._context, record)
        head = await self._project_change_sets.displayed_head(record, collection)
        if await self._project_change_sets.authors(change_set_id) != {actor}:
            return False
        if await merged_in_git(self._context, record):
            return False  # a stop after Git merged it: a scrap would contradict Git
        try:
            await self._reviews.decide(
                change_set_id,
                kind=ReviewDecisionKind.SCRAP,
                reviewed_head=head,
                covered_items=frozenset(),
                comment=reason,
                actor=actor,
                second_reviewer_required=no_author,  # a scrap counts no coverage
            )
        except DmwError as error:
            moved = error.code is ErrorCode.CONTENT_VERSION_CONFLICT and (
                await self._project_change_sets.displayed_head(record, collection) != head
            )  # a commit after the review's read, before Git's: as stale
            if error.code is not ErrorCode.REVIEW_DECISION_STALE and not moved:
                raise
            return False
        return True
