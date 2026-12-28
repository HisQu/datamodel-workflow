"""`subjects_read_by`: which subjects of a project's discussions someone reads, for a route or an
agent tool that may already read the project. A Run's entry is read by whoever reads the Run
(module C's `RunVisibility`); every other subject by whoever reads the project."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.reviews import SubjectKind
from dmw.kernel.refs import ThreadEntryRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.reviews import DiscussionSubject
    from dmw.content.public.services import SubjectReading
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads import ThreadsModule


def subjects_read_by(threads: ThreadsModule, reader: UserId) -> SubjectReading:
    async def reads(
        project_id: ProjectId, subjects: Sequence[DiscussionSubject]
    ) -> Sequence[DiscussionSubject]:
        if all(subject.kind is not SubjectKind.THREAD_ENTRY for subject in subjects):
            return subjects
        runs = await threads.reads.visibility.scope(reader, (project_id,))
        return [
            subject
            for subject in subjects
            if subject.kind is not SubjectKind.THREAD_ENTRY
            or runs.covers(project_id, ThreadEntryRef.parse(subject.value).thread_id)
        ]

    return reads
