"""Spec: T-9, F55 (Sol audit at 18dcf7e58, item 1): a host offer is accepted with the route and
profile the taker chose, in one step; a message waiting for the agent then runs with them, never
the previous host's. Fictional people, devices and texts only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, HostOfferId, UserId
from dmw.threads.domain.entries import HostChangedPayload
from tests.threads.hub_support import connected
from tests.threads.removed_projects import every_project

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = pytest.mark.mongo_integration

APPROVED_WITHIN: Final = 30.0
"""Far above a hand-off's few writes; a hand-off waiting on its own lock never returns."""


@pytest.mark.asyncio
async def test_an_accepted_offer_sets_the_takers_settings_before_anything_runs(
    world: World,
) -> None:
    """T-9, F55 (Sol audit at 18dcf7e58, item 1): the taker accepts with the route and profile
    they chose, in one step; a message waiting for the agent then runs with them, never the
    previous host's. Settings that would not be kept refuse the acceptance and write nothing."""
    offers = world.threads.offers
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Hand over the fictional entry",
        workflow=world.workflow,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id
    await world.threads.conversation.append_message(
        thread_id,
        text="Who petitioned for the benefice in Sonstwo?",
        mentions=(),
        client_key="pending-ask",
        actor=world.host,
    )
    taker = UserId.generate()
    taker_connector = ConnectorId.generate()
    world.identity.connectors[taker_connector] = taker
    offer = await offers.offer_host(thread_id, taker, world.host)
    chosen = world.settings().model_copy(update={"permission_profile": "taker-profile"})
    unusable = chosen.model_copy(update={"history_preamble": "fictional-unknown-method"})
    async with connected(world, connector_id=taker_connector):
        last = (await world.threads.reads.overview(thread_id)).loaded.view.last_number
        with pytest.raises(DmwError) as refused:
            await offers.accept(
                HostOfferId(offer.offer_id),
                connector_id=taker_connector,
                expected_last_entry=last,
                actor=taker,
                settings=unusable,
            )
        assert refused.value.code is ErrorCode.INVALID_VALUE
        still_open = await world.threads.offers.open_offers_to(taker, readable=every_project)
        assert [str(o.offer.offer_id) for o in still_open] == [str(offer.offer_id)], "undecided"
        async with asyncio.timeout(APPROVED_WITHIN):
            taken = await offers.accept(
                HostOfferId(offer.offer_id),
                connector_id=taker_connector,
                expected_last_entry=last,
                actor=taker,
                settings=chosen,
            )
        entries = await world.threads.reads.entries(thread_id, after=0, limit=200)
    assert taken.view.host == str(taker)
    assert taken.view.settings.permission_profile == "taker-profile"
    # One stored event (Johannes, 26 Nov): the host change carries the taker's settings.
    (handed_over,) = [entry.payload for entry in entries if entry.kind.value == "host_changed"]
    assert isinstance(handed_over, HostChangedPayload)
    assert handed_over.settings is not None
    assert handed_over.settings.settings.permission_profile == "taker-profile"
    assert "settings_changed" not in [entry.kind.value for entry in entries]
