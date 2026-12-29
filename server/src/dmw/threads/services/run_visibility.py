"""`RunVisibility`: which Runs one reader reads (`domain/run_scope.py`; See others' Runs, PRV-141).
The one place module C decides it: the routes, the live
socket and feed, search, the agent tools, a start's bound outputs and a prompt's earlier
results all ask here, after the reader's access to the project was checked. Module A answers
who sees others' Runs (`PeoplePermissions`); without it, as in tests of module C alone,
everyone does.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.threads.domain.run_scope import RunScope

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.kernel.ids import ProjectId, ThreadId, UserId
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.ports import PeoplePermissions


@final
class RunVisibility:
    __slots__ = ("_people", "_storage")

    def __init__(self, storage: ThreadsStorage, people: PeoplePermissions | None) -> None:
        self._storage = storage
        self._people = people

    async def scope(self, reader: UserId, project_ids: Collection[ProjectId]) -> RunScope:
        """The Runs the reader reads in these projects."""
        whole: set[ProjectId] = set()
        partial: list[ProjectId] = []
        for project_id in project_ids:
            if await self.sees_all(reader, project_id):
                whole.add(project_id)
            else:
                partial.append(project_id)
        if not partial:
            return RunScope.whole(whole)
        storage = self._storage
        return RunScope(
            frozenset(whole),
            await storage.threads.taken_part_in(partial, reader)
            | await storage.entries.written_in(partial, reader),
        )

    async def sees(self, reader: UserId, record: ThreadRecord) -> bool:
        """Whether the reader reads this Run."""
        return (
            reader in (record.created_by, record.host)
            or await self.sees_all(reader, record.project_id)
            or await self._storage.entries.wrote_in(record.thread_id, record.project_id, reader)
        )

    async def sees_in(
        self, reader: UserId, project_id: ProjectId, record: ThreadRecord | None
    ) -> bool:
        """Whether the record is a Run of this project the reader reads."""
        return (
            record is not None
            and record.project_id == project_id
            and await self.sees(reader, record)
        )

    async def among(
        self, records: Collection[ThreadRecord], reader: UserId
    ) -> dict[ThreadId, ThreadRecord]:
        """Those of these Runs the reader reads: the rule of `sees` for many, with one query for
        those they wrote in, and module A asked once for each project a Run is still open in."""
        read = {
            record.thread_id for record in records if reader in (record.created_by, record.host)
        }
        others = [record for record in records if record.thread_id not in read]
        read |= await self._storage.entries.written_among(
            {(record.project_id, record.thread_id) for record in others}, reader
        )
        whole = {
            project_id
            for project_id in {
                record.project_id for record in others if record.thread_id not in read
            }
            if await self.sees_all(reader, project_id)
        }
        return {
            record.thread_id: record
            for record in records
            if record.thread_id in read or record.project_id in whole
        }

    async def readable(
        self, runs: Collection[tuple[ProjectId, ThreadId]], reader: UserId
    ) -> dict[tuple[ProjectId, ThreadId], ThreadRecord]:
        """The records of these Runs, each named with its project, that the reader reads. One
        that never was, is gone or belongs to another project is left out like an unreadable one."""
        found = await self._storage.threads.find_many(list({thread_id for _, thread_id in runs}))
        read = await self.among(
            [record for record in found if (record.project_id, record.thread_id) in runs], reader
        )
        return {(record.project_id, record.thread_id): record for record in read.values()}

    async def sees_all(self, reader: UserId, project_id: ProjectId) -> bool:
        """Whether the reader reads every Run in the project, and every batch."""
        return self._people is None or reader in await self._people.see_others_runs(
            project_id, (reader,)
        )
