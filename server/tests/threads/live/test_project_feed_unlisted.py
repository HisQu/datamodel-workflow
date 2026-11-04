"""Spec (F158 part 3, its owner's decision of 3 Nov, 23:56; Johannes, 23:45: a person removes a
broken Run in the app): a Run removed while browsers follow its project leaves each list that
held it at once (`thread_unlisted`), once; a list that never held it hears nothing."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pytest

from dmw.kernel.ids import ProjectId, ThreadId, UserId
from dmw.threads.live.hub import LiveConnection
from dmw.threads.live.messages import ThreadUnlistedMessage
from dmw.threads.live.project_feed import ProjectFeed

if TYPE_CHECKING:
    from dmw.threads.live.hub import BrowserSocket
    from dmw.threads.live.messages import LiveModel, ThreadListing
    from dmw.threads.services.thread_reads.reads import ThreadReads

pytestmark = pytest.mark.asyncio


class _Removed:
    """The reads once the Run is gone: it has no list line."""

    async def listing(self, thread_id: ThreadId) -> ThreadListing | None:
        del thread_id
        return None


def _following(project: ProjectId, lines: dict[str, ThreadListing]) -> LiveConnection:
    return LiveConnection(
        socket=cast("BrowserSocket", object()), user_id=UserId.generate(), projects={project: lines}
    )


async def test_a_removed_run_leaves_every_list_that_held_it_once() -> None:
    project, run = ProjectId.generate(), ThreadId.generate()
    sent: list[tuple[LiveConnection, LiveModel]] = []
    feed = ProjectFeed(
        cast("ThreadReads", _Removed()),
        lambda connection, message: sent.append((connection, message)),
    )
    held = _following(project, {str(run): cast("ThreadListing", object())})
    not_held = _following(project, {})

    await feed.thread_changed([held, not_held], run, project)
    await feed.thread_changed([held, not_held], run, project)

    unlisted = ThreadUnlistedMessage(
        type="thread_unlisted", project_id=str(project), thread_id=str(run)
    )
    assert sent == [(held, unlisted)]
    assert held.projects[project] == {}
