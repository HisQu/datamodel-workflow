"""Which Runs one reader reads (brief of 9 Dec, run-visibility; Johannes, 9 Dec 16:02: "we also
need thread visibility controls for subannotators so that they can't see the threads of each
other"). Someone module A lets see others' Runs reads every Run of the project; anyone else
only the Runs they started, host or wrote in. In-memory stand-ins for module A and storage;
fictional identifiers only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.kernel.ids import ProjectId, ThreadId, UserId
from dmw.threads.domain.run_scope import RunScope
from dmw.threads.services.thread_reads.run_visibility import RunVisibility

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.ports import PeoplePermissions

pytestmark = pytest.mark.asyncio

OPEN, STUDY = ProjectId.generate(), ProjectId.generate()
"""A project where everyone sees others' Runs, and one where annotators see only their own."""
CURATOR, ANNOTATOR, OTHER = UserId.generate(), UserId.generate(), UserId.generate()
STARTED, HOSTED, WRITTEN_IN, OTHERS = (ThreadId.generate() for _ in range(4))


class _People:
    """Module A: in the study, only the curator sees others' Runs."""

    async def see_others_runs(
        self, project_id: ProjectId, people: Collection[UserId]
    ) -> frozenset[UserId]:
        return frozenset(p for p in people if project_id == OPEN or p == CURATOR)


def _record(thread_id: ThreadId, *, created_by: UserId, host: UserId) -> ThreadRecord:
    return cast(
        "ThreadRecord",
        SimpleNamespace(thread_id=thread_id, project_id=STUDY, created_by=created_by, host=host),
    )


RECORDS = {
    STARTED: _record(STARTED, created_by=ANNOTATOR, host=OTHER),
    HOSTED: _record(HOSTED, created_by=OTHER, host=ANNOTATOR),
    WRITTEN_IN: _record(WRITTEN_IN, created_by=OTHER, host=OTHER),
    OTHERS: _record(OTHERS, created_by=OTHER, host=OTHER),
}


def _storage() -> ThreadsStorage:
    async def taken_part_in(projects: Sequence[ProjectId], reader: UserId) -> frozenset[ThreadId]:
        return frozenset(
            run
            for run, record in RECORDS.items()
            if record.project_id in projects and reader in (record.created_by, record.host)
        )

    async def written_in(projects: Sequence[ProjectId], writer: UserId) -> frozenset[ThreadId]:
        return frozenset({WRITTEN_IN}) if STUDY in projects and writer == ANNOTATOR else frozenset()

    async def wrote_in(thread_id: ThreadId, project_id: ProjectId, writer: UserId) -> bool:
        return thread_id in await written_in((project_id,), writer)

    return cast(
        "ThreadsStorage",
        SimpleNamespace(
            threads=SimpleNamespace(taken_part_in=taken_part_in),
            entries=SimpleNamespace(written_in=written_in, wrote_in=wrote_in),
        ),
    )


def _visibility() -> RunVisibility:
    return RunVisibility(_storage(), cast("PeoplePermissions", _People()))


async def test_an_annotator_reads_only_the_runs_they_started_host_or_wrote_in() -> None:
    visibility = _visibility()
    scope = await visibility.scope(ANNOTATOR, (OPEN, STUDY))
    assert scope == RunScope(frozenset({OPEN}), frozenset({STARTED, HOSTED, WRITTEN_IN}))
    assert [await visibility.sees(ANNOTATOR, record) for record in RECORDS.values()] == [
        True,
        True,
        True,
        False,
    ]


async def test_someone_who_sees_others_runs_reads_every_run() -> None:
    visibility = _visibility()
    assert await visibility.scope(CURATOR, (OPEN, STUDY)) == RunScope.whole({OPEN, STUDY})
    assert all([await visibility.sees(CURATOR, record) for record in RECORDS.values()])


async def test_without_module_a_everyone_reads_every_run() -> None:
    visibility = RunVisibility(_storage(), None)
    assert await visibility.scope(ANNOTATOR, (STUDY,)) == RunScope.whole({STUDY})
    assert await visibility.sees(ANNOTATOR, RECORDS[OTHERS])
