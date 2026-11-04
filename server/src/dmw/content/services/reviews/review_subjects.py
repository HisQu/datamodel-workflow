"""Which Thread step decides a change set (ADR-0026-D3): claimed by the first review step
asked for it, read by everyone else. The change sets of Runs being erased are
`change_sets/run_proposal_erasure.py`'s."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.reviews.subjects import ReviewSubject

if TYPE_CHECKING:
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import ChangeSetId, ThreadId


@final
class ReviewSubjectService:
    __slots__ = ("_context",)

    def __init__(self, context: ContentContext) -> None:
        self._context = context

    async def claim(
        self, change_set_id: ChangeSetId, *, thread_id: ThreadId, step_key: str
    ) -> ReviewSubject:
        """The change set's review subject: this step, unless another claimed it first."""
        records = self._context.records
        await records.ensure_ready()
        return await records.review_subjects.claim(
            ReviewSubject(
                change_set_id=change_set_id,
                thread_id=thread_id,
                step_key=step_key,
                claimed_at=self._context.now(),
            )
        )

    async def find(self, change_set_id: ChangeSetId) -> ReviewSubject | None:
        await self._context.records.ensure_ready()
        return await self._context.records.review_subjects.find(change_set_id)
