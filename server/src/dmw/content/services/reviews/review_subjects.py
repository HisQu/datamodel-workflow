"""Which Thread step decides a change set (ADR-0026-D3): claimed by the first review step
asked for it, read by everyone else. And, for the erasure of Runs (F158 part 3), every change
set a set of Runs touched: proposed from their entries, or decided by their review steps."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, final

from dmw.content.reviews.subjects import ReviewSubject

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import ChangeSetId, ThreadId


@dataclass(frozen=True, slots=True)
class RunChangeSet:
    change_set_id: str
    state: str
    via: Literal["proposed", "reviewed"]
    """Proposed from one of the Runs' entries, or decided by one of their review steps."""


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

    async def change_sets_of_runs(self, thread_ids: Sequence[ThreadId]) -> tuple[RunChangeSet, ...]:
        """Every change set these Runs proposed or reviewed, by ID; a change set is someone's
        content, so an erasure keeps a Run that has one (it names them)."""
        records = self._context.records
        await records.ensure_ready()
        found: dict[str, RunChangeSet] = {}
        for record in await records.change_sets.list_from_threads(thread_ids):
            identifier = str(record.change_set_id)
            found[identifier] = RunChangeSet(identifier, record.state.value, "proposed")
        for subject in await records.review_subjects.list_of_threads(thread_ids):
            identifier = str(subject.change_set_id)
            if identifier not in found:
                reviewed = await records.change_sets.find(subject.change_set_id)
                state = reviewed.state.value if reviewed is not None else "gone"
                found[identifier] = RunChangeSet(identifier, state, "reviewed")
        return tuple(found[key] for key in sorted(found))
