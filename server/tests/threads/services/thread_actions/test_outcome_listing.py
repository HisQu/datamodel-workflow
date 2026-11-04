"""Spec: W-22 X02, one status on a Thread's list line and its page, and ADR-0026-D4: a change
set's outcome notice, however it reaches its Thread, moves the Thread's list line, the stored
record the Thread list reads, as it moves its page, and the list's live feed is told. Fictional
data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.reviews import ReviewDecisionKind
from dmw.content.public.versioning import ChangeSetEvent
from dmw.kernel.ids import UserId
from dmw.threads import thread_facts
from dmw.threads.events import ThreadListingChanged
from dmw.threads.services.thread_actions.review_outcomes import ReviewOutcomes
from tests.threads.services.thread_actions.test_change_set_reviews import (
    _answer,
    _notices,
    _review_waiting,
)

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def test_an_outcome_notice_moves_the_list_line_as_the_page(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol high r1 on the stale Runs list (4 Nov): outcome notices were appended without the
    runner's refresh, so a Run's page showed what became of its change set while its list line
    kept the state before. Here the notice comes by the outbox sweep, after the curator's
    answer has moved the list line."""

    async def lost(outcomes: ReviewOutcomes, change_set_id: object) -> None:
        del outcomes, change_set_id  # the process stops before the notice is written

    loaded, request, change_set = await _review_waiting(world)
    thread_id = loaded.thread.thread_id
    curator = UserId.generate()
    world.curation.curators.add(curator)
    with monkeypatch.context() as patch:
        patch.setattr(ReviewOutcomes, "note", lost)
        await _answer(
            world,
            loaded,
            request,
            ReviewDecisionKind.SCRAP,
            change_set.head,
            by=curator,
            comment="Superseded by a fictional rewrite.",
        )
    told: list[ThreadId] = []

    async def heard(event: ThreadListingChanged) -> None:
        told.append(event.thread_id)

    world.events.subscribe(ThreadListingChanged, heard)
    await world.threads.review_outcomes.sweep()

    (notice,) = await _notices(world, loaded)
    assert notice.outcome is ChangeSetEvent.SCRAP
    page = thread_facts(await world.threads.reads.overview(thread_id)).projection
    line = await world.threads.reads.listing(thread_id)
    assert line is not None
    assert (line.projection.through_entry, line.projection.display_status) == (
        page.through_entry,
        page.display_status,
    ), "the list line has the notice the page has"
    assert thread_id in told, "the list's live feed hears of the notice"
