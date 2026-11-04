"""What a merge is asked before Git merges: each admission gets the change set, the head being
merged and the target head the merge then moves from, and raises to refuse it
(`ChangeSetService.admit_merges_with`). The composition root asks them all, in order."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.kernel.refs import GitObjectId

type MergeAdmission = Callable[[ChangeSetRecord, GitObjectId, GitObjectId | None], Awaitable[None]]


def all_admissions(*admissions: MergeAdmission) -> MergeAdmission:
    """One admission that asks each of `admissions` in order; the first refusal stands."""

    async def admit(
        record: ChangeSetRecord, head: GitObjectId, target_head: GitObjectId | None
    ) -> None:
        for admission in admissions:
            await admission(record, head, target_head)

    return admit
