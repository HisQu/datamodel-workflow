"""Thread search in bounded pages (threads.md T-13): titles first, then entries, each hit on
exactly one page, and an excluded Thread left out by the query rather than after it."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.threads import LoadedThread
    from dmw.threads.services.thread_reads.read_values import SearchHit
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

QUERY = "heron"


async def _thread(world: World, title: str, messages: int) -> LoadedThread:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title=title,
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key=title,
    )
    for index in range(messages):
        await world.threads.conversation.append_message(
            loaded.thread.thread_id,
            text=f"Fictional heron sighting {index}.",
            mentions=(),
            client_key=f"{title}-{index}",
            actor=world.host,
        )
    return loaded


def _identity(hit: SearchHit) -> str:
    return str(hit.entry) if hit.entry is not None else f"title:{hit.thread_id}"


async def test_pages_cover_every_hit_once_and_end_without_a_next_offset(world: World) -> None:
    await _thread(world, "Fictional heron survey", 3)
    await _thread(world, "Fictional pond notes", 2)
    everything = await world.threads.reads.search_page([world.project_id], QUERY, limit=50)
    assert everything.next_offset is None
    messages = [
        hit for hit in everything.hits if hit.snippet.startswith("Fictional heron sighting")
    ]
    assert len(messages) == 5
    assert everything.hits[0].entry is None, "titles come first"

    paged: list[SearchHit] = []
    offset: int | None = 0
    while offset is not None:
        page = await world.threads.reads.search_page(
            [world.project_id], QUERY, limit=4, offset=offset
        )
        assert len(page.hits) <= 4
        paged.extend(page.hits)
        offset = page.next_offset
    assert [_identity(hit) for hit in paged] == [_identity(hit) for hit in everything.hits]
    assert all(hit.author_user_id == str(world.host) for hit in paged if hit.entry is not None)


async def test_an_excluded_thread_does_not_shorten_a_page(world: World) -> None:
    own = await _thread(world, "Fictional heron survey", 4)
    await _thread(world, "Fictional pond notes", 2)
    page = await world.threads.reads.search_page(
        [world.project_id], QUERY, limit=2, exclude_thread=own.thread.thread_id
    )
    assert len(page.hits) == 2
    assert all(hit.thread_id != own.thread.thread_id for hit in page.hits)
    assert page.next_offset is None


async def test_a_negative_offset_is_refused(world: World) -> None:
    with pytest.raises(DmwError) as refused:
        await world.threads.reads.search_page([world.project_id], QUERY, limit=2, offset=-1)
    assert refused.value.code is ErrorCode.INVALID_VALUE
