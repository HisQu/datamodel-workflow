"""What the placement tests share: their clock, their project, an idle Thread's activity, and
module C's runner as the placement service uses it."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final

from dmw.kernel.ids import ProjectId, ThreadId
from dmw.threads.domain.placements import ThreadActivity

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

NOW: Final = datetime(2026, 10, 27, 12, 0, tzinfo=UTC)
LATER: Final = NOW + timedelta(hours=3)
PROJECT: Final = ProjectId.generate()
IDLE: Final = ThreadActivity(working=False, asks_for_input=False)


def placement_runner(
    view: object, *, last_entry_at: datetime = NOW, first_own_number: int = 1
) -> SimpleNamespace:
    """Module C's runner as the service uses it: the Thread's lock and its folded log, whose
    newest entry was written at `last_entry_at`."""

    @asynccontextmanager
    async def held(thread_id: ThreadId) -> AsyncIterator[None]:
        del thread_id
        yield

    async def load(thread_id: ThreadId) -> object:
        thread = SimpleNamespace(thread_id=thread_id, first_own_number=first_own_number)
        return SimpleNamespace(thread=thread, view=view, path=(SimpleNamespace(at=last_entry_at),))

    return SimpleNamespace(locks=SimpleNamespace(held=held), load=load)
