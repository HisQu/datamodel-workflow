"""The heartbeat of an open review page (curation-ui.md CU-10, presence).

Each heartbeat says which unit the person looks at and answers with who else is here,
the head, and an activity stamp that changes with every decision, mark, candidate
proposal or review request. So the page sees a new head ("reload") and others' work
without a push channel of its own. Presence stays in memory (`ReviewPresence`); the stamp
is read from the records at each heartbeat.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.reviews.presence import ReviewPresence

if TYPE_CHECKING:
    from dmw.content.reviews.presence import Presence
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import ChangeSetId, UserId
    from dmw.kernel.refs import GitObjectId


@dataclass(frozen=True, slots=True)
class PresenceView:
    head: GitObjectId
    activity: str
    """Changes with every decision, mark, candidate proposal or request on the change set."""
    present: tuple[Presence, ...]


@final
class ReviewPresenceService:
    __slots__ = ("_context", "_presence", "_project_change_sets")

    def __init__(
        self, context: ContentContext, *, project_change_sets: ProjectChangeSetService
    ) -> None:
        self._context = context
        self._project_change_sets = project_change_sets
        self._presence = ReviewPresence(context.now)

    async def beat(
        self, change_set_id: ChangeSetId, *, user: UserId, unit_key: str | None
    ) -> PresenceView:
        record, collection = await self._project_change_sets.project_change_set(change_set_id)
        head = await self._project_change_sets.displayed_head(record, collection)
        return PresenceView(
            head=head,
            activity=await self._activity(change_set_id, record.revision),
            present=self._presence.beat(change_set_id, user, unit_key),
        )

    def leave(self, change_set_id: ChangeSetId, *, user: UserId) -> None:
        self._presence.leave(change_set_id, user)

    async def _activity(self, change_set_id: ChangeSetId, revision: int) -> str:
        records = self._context.records
        await records.ensure_ready()
        decisions = await records.review_decisions.list_for(change_set_id)
        marks = await records.review_marks.list_for(change_set_id)
        candidates = await records.term_candidates.list_for(change_set_id)
        requests = await records.review_requests.list_for(change_set_id)
        hasher = hashlib.sha256(f"{revision}|{len(decisions)}".encode())
        for mark in marks:
            hasher.update(f"|m{mark.reviewer}{mark.unit_key}{mark.at.isoformat()}".encode())
        for candidate in candidates:
            hasher.update(f"|c{candidate.candidate_id}{candidate.revision}".encode())
        for request in requests:
            hasher.update(f"|r{request.request_id}{request.revision}".encode())
        return hasher.hexdigest()[:16]
