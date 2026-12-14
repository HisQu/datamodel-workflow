"""Module A's curation answers for module C's tests (ADR-0026-D7). Fictional users only."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dmw.content.public.reviews import no_author
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads import CuratorStanding

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.project import ItemLocation
    from dmw.content.public.reviews import ReviewDecisionKind
    from dmw.data import ExtractionRecord
    from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId, UserId


@dataclass
class FakeCuration:
    """Module A's curation answers: each curator here curates every touched item but those
    in `not_curated`, and every knowledge-data result (ADR-0026 slice 3a)."""

    curators: set[UserId] = field(default_factory=set)
    not_curated: set[ItemId] = field(default_factory=set)

    async def curates(self, actor: UserId, record: ExtractionRecord) -> bool:
        del record
        return actor in self.curators

    async def merges_corpus_change(self, actor: UserId, change_set_id: ChangeSetId) -> bool:
        del change_set_id
        return actor in self.curators

    async def standing(
        self,
        project_id: ProjectId,
        actor: UserId,
        touched: Sequence[ItemLocation],
        decision: ReviewDecisionKind,
        *,
        change_set_id: ChangeSetId | None,
    ) -> CuratorStanding:
        del project_id, decision, change_set_id
        covered = frozenset(item for item in touched if item.item_id not in self.not_curated)
        if actor not in self.curators or (touched and not covered):
            raise DmwError(ErrorCode.PERMISSION_DENIED, "Not a fictional curator.")
        return CuratorStanding(covered_items=covered, grants=(), second_reviewer_required=no_author)
