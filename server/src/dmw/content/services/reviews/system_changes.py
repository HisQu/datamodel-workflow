"""A system change: a change set the installation proposes in a project for what a release
ships, merged through the review's one merge (`ReviewService.merge`) with the standing module
A's composition gives the installation (`SystemMergeStanding`). The merge rules apply to it as
to anyone, and one they refuse raises and stays open with its findings, for its curators.
Where the project's rules withhold the standing (MA-C1), it stays open for them too.

Its callers: the move to the DMW process ontology 1.0.0 (V21) and the DMW library's updates
(ADR-0037 D2 and D3 as amended on 2 Nov). The standing decides who may merge in a team's
project, so it is built provisionally, awaiting acceptance (AGENTS.md `provisional-builds`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from dmw.content.domain.project_items import ChangeSetView
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.reviews.reviews import ReviewService
    from dmw.kernel.ids import ProjectId, UserId


@dataclass(frozen=True, slots=True)
class SystemMergeStanding:
    """The installation's standing to merge its system change in one project, as module A's
    composition gives it: what the review's merge takes from a curator (reviews.md R-2)."""

    covered_items: frozenset[ItemLocation]
    second_reviewer_required: bool


type StandingOf = Callable[
    [ProjectId, Sequence[ItemLocation]], Awaitable[SystemMergeStanding | None]
]
"""The installation's standing for a system change touching these items in one project;
`None` where the project's rules leave its system changes to its curators (MA-C1)."""


@final
class SystemChanges:
    __slots__ = ("_project_change_sets", "_reviews")

    def __init__(
        self, *, project_change_sets: ProjectChangeSetService, reviews: ReviewService
    ) -> None:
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
        `False`, leaving it open, where the project's rules withhold that standing. What the
        review refuses raises, as for anyone."""
        change_set_id = proposed.record.change_set_id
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
