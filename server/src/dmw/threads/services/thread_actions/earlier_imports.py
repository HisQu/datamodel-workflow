"""The Run an earlier import of a recording made in the project, for a person who reads it
(Thread import). To anyone else the recording is in the project already, and nothing more is
said: importing it again hands over no Run and adds nothing to one."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId

if TYPE_CHECKING:
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.run_visibility import RunVisibility


async def earlier_import(
    storage: ThreadsStorage,
    visibility: RunVisibility,
    reader: UserId,
    project_id: ProjectId,
    recording_sha256: str,
) -> ThreadRecord | None:
    """The earlier import's Run, whole or in part; `None` if there was none. Refused
    (`recording_imported`) unless `reader` reads it, or while its record is not written yet."""
    found = await storage.imports.thread_of(project_id, recording_sha256)
    if found is None:
        return None
    record = await storage.threads.find(ThreadId(found))
    if record is None or not await visibility.sees_in(reader, project_id, record):
        raise recording_imported()
    return record


def recording_imported() -> DmwError:
    """One answer for a Run the person may not read, one removed meanwhile and an import under
    way."""
    return DmwError(
        ErrorCode.RESOURCE_ALREADY_EXISTS,
        "This recording is in the project already, or is being imported now.",
        details={"reason": "recording_imported"},
    )
