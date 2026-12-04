"""A server stop inside a keyed start (threads.md T-3; BA15D-01), for the tests of its owner and
its callers. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.entries import ThreadStartedPayload
from dmw.threads.services.thread_log.log import ThreadLog

if TYPE_CHECKING:
    import pytest

    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.thread_log.log import AppendedEntry, EntryDraft


def cut_off_after_the_record(monkeypatch: pytest.MonkeyPatch, subject: str | None) -> None:
    """The first start about `subject` (any, for `None`) stops after its Thread record is
    written, before its first entry, as a server stop there leaves it."""
    append = ThreadLog.append
    stops = ["the first start"]

    async def stopping_append(
        self: ThreadLog, thread: ThreadRecord, draft: EntryDraft, *, expected_last: int | None
    ) -> AppendedEntry:
        started = draft.payload
        if (
            stops
            and isinstance(started, ThreadStartedPayload)
            and subject in {None, started.bindings.subject}
        ):
            stops.pop()
            raise DmwError(ErrorCode.INTERNAL_ERROR, "A fictional stop.")
        return await append(self, thread, draft, expected_last=expected_last)

    monkeypatch.setattr(ThreadLog, "append", stopping_append)
