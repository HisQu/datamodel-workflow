"""Store imported seed reviews as immutable external evidence, separate from decisions."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.content.reviews.history import ReviewHistory
    from dmw.content.services.change_sets.change_sets import ChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import ChangeSetId


class ImportedHistoryService:
    def __init__(self, context: ContentContext, change_sets: ChangeSetService) -> None:
        self._context, self._change_sets = context, change_sets

    async def read(self, change_set_id: ChangeSetId) -> ReviewHistory | None:
        return (await self._change_sets.change_set(change_set_id)).imported_review_history

    async def restore(self, change_set_id: ChangeSetId, history: ReviewHistory) -> ReviewHistory:
        """Append once; retrying identical evidence is safe. No local decision is made."""
        record = await self._change_sets.change_set(change_set_id)
        if record.imported_review_history is not None:
            if record.imported_review_history.portable() != history.portable():
                raise DmwError(
                    ErrorCode.INVALID_VALUE, "This replay already has different historical reviews."
                )
            return record.imported_review_history
        if record.state is not history.state:
            raise DmwError(
                ErrorCode.INVALID_VALUE, "Replay state differs from the historical change set."
            )
        await self._context.records.change_sets.replace(
            replace(
                record,
                revision=record.revision + 1,
                imported_review_history=history,
            )
        )
        return history
