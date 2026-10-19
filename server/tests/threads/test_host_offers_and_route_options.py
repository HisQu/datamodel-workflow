"""Host offers as their recipient finds them (Q-60), and which of a connector's routes can
run a Thread's turns before it goes live (Q-63): what the manifest does not know stays
unknown and counts as a gap. Fictional people, devices and texts only."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content import RequiredCapabilities
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, HostOfferId, UserId
from dmw.threads import (
    AgentRoute,
    Capability,
    CapabilityGap,
    CapabilityReport,
    RouteCapabilities,
)
from dmw.threads.preparation.capabilities import capability_gaps
from tests.content.mongo_support import THREAD_GAPS_TEST_DATABASE_PREFIX, mongo_test_settings
from tests.threads.fictional_threads import AGENT_ID, capability_report
from tests.threads.hub_support import connected
from tests.threads.support import MANIFEST, threads_settings_toml

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.config import DmwSettings
    from dmw.kernel.ids import ThreadId
    from dmw.threads import LoadedThread, StoredHostOffer
    from tests.threads.support import World

pytestmark = pytest.mark.mongo_integration

UNLISTED_AGENT: Final = "unlisted"


@pytest.fixture
def threads_settings(tmp_path: Path) -> DmwSettings:
    """The `world` fixture over a `test_gaps2_` database."""
    manifest = tmp_path / "model-capabilities.toml"
    manifest.write_text(MANIFEST, encoding="utf-8")
    return mongo_test_settings(
        tmp_path,
        database_prefix=THREAD_GAPS_TEST_DATABASE_PREFIX,
        extra_configuration=threads_settings_toml(manifest.as_posix()),
    )


async def _start(world: World) -> LoadedThread:
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Hand over the fictional entry",
        workflow=world.workflow,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )


async def _open_to(world: World, user: UserId) -> list[str]:
    open_offers = await world.threads.offers.open_offers_to(user)
    return [str(open_offer.offer.offer_id) for open_offer in open_offers]


async def _open_in(world: World, thread_id: ThreadId) -> list[str]:
    offers = await world.threads.offers.open_offers_of_thread(thread_id, world.host)
    return [str(offer.offer_id) for offer in offers]


def _key(offer: StoredHostOffer) -> HostOfferId:
    return HostOfferId(offer.offer_id)


@pytest.mark.asyncio
async def test_an_offer_is_listed_for_its_recipient_until_decided_or_expired(world: World) -> None:
    offers = world.threads.offers
    loaded = await _start(world)
    thread_id = loaded.thread.thread_id
    recipient = UserId.generate()
    bystander = UserId.generate()

    declined = await offers.offer_host(thread_id, recipient, world.host)
    (listed,) = await offers.open_offers_to(recipient)
    assert str(listed.offer.offer_id) == str(declined.offer_id)
    assert listed.thread.title == "Hand over the fictional entry"
    assert await _open_to(world, bystander) == []
    assert await _open_to(world, world.host) == [], "the host's own offer is not their inbox"
    assert await _open_in(world, thread_id) == [str(declined.offer_id)]
    assert await offers.open_offers_of_thread(thread_id, recipient) == [], "only the host's"
    await offers.decline(_key(declined), recipient)
    assert await _open_to(world, recipient) == []
    assert await _open_in(world, thread_id) == []

    withdrawn = await offers.offer_host(thread_id, recipient, world.host)
    await offers.withdraw(_key(withdrawn), world.host)
    assert await _open_to(world, recipient) == []

    expired = await offers.offer_host(thread_id, recipient, world.host)
    world.clock.advance(timedelta(hours=24, minutes=1))
    assert await _open_to(world, recipient) == []
    assert await _open_in(world, thread_id) == []

    accepted = await offers.offer_host(thread_id, recipient, world.host)
    assert await _open_to(world, recipient) == [str(accepted.offer_id)]
    connector_id = ConnectorId.generate()
    world.identity.connectors[connector_id] = recipient
    async with connected(world, connector_id=connector_id):
        await offers.accept(
            _key(accepted),
            connector_id=connector_id,
            expected_last_entry=loaded.view.last_number,
            actor=recipient,
        )
    assert await _open_to(world, recipient) == []
    assert str(expired.offer_id) not in await _open_to(world, recipient)


def _report_with_unlisted_agent() -> CapabilityReport:
    report = capability_report()
    agents = report["agents"]
    assert isinstance(agents, list)
    listed = agents[0]
    assert isinstance(listed, dict)
    unlisted = {
        **listed,
        "agent_id": UNLISTED_AGENT,
        "agent_info": {"name": "unlisted-agent", "title": None, "version": None},
        "models": [],
    }
    return CapabilityReport.model_validate({**report, "agents": [*agents, unlisted]})


@pytest.mark.asyncio
async def test_route_options_name_what_each_turn_lacks_and_keep_unknown_unknown(
    world: World,
) -> None:
    loaded = await _start(world)
    thread_id = loaded.thread.thread_id
    options = world.threads.route_options
    assert await options.for_thread(thread_id, world.connector_id, world.host) == [], (
        "nothing before the first report"
    )
    await world.threads.storage.reports.store(
        world.connector_id, world.host, _report_with_unlisted_agent(), world.clock.now()
    )

    by_route = {
        (option.route.agent_id, option.route.model_id): option
        for option in await options.for_thread(thread_id, world.connector_id, world.host)
        if isinstance(option.route, AgentRoute)
    }
    assert set(by_route) == {(AGENT_ID, None), (AGENT_ID, "fake-model-a"), (UNLISTED_AGENT, None)}
    known = by_route[(AGENT_ID, "fake-model-a")]
    assert known.runs_every_turn
    assert [fit.step_key for fit in known.fits] == [None, "annotate"], "reply turns, then steps"
    unknown = by_route[(UNLISTED_AGENT, None)]
    assert unknown.capabilities.available
    assert unknown.capabilities.tools is Capability.UNKNOWN
    assert not unknown.runs_every_turn
    annotate = next(fit for fit in unknown.fits if fit.step_key == "annotate")
    assert set(annotate.gaps) == {
        CapabilityGap("text", Capability.UNKNOWN),
        CapabilityGap("tools", Capability.UNKNOWN),
        CapabilityGap("minimum_context_tokens", Capability.UNKNOWN),
    }

    with pytest.raises(DmwError) as foreign:
        await options.for_thread(thread_id, world.connector_id, UserId.generate())
    assert foreign.value.code is ErrorCode.RESOURCE_NOT_FOUND


def test_capability_gaps_tell_lacking_from_unknown() -> None:
    required = RequiredCapabilities(
        text=True,
        reasoning=True,
        tools=True,
        skills=False,
        image_input=True,
        minimum_context_tokens=300_000,
    )
    route = RouteCapabilities(
        available=True,
        unavailable_reason=None,
        agent_name="fake-agent",
        text=Capability.YES,
        reasoning=Capability.NO,
        tools=Capability.YES,
        skills=Capability.NO,
        image_input=Capability.UNKNOWN,
        context_tokens=200_000,
    )
    assert capability_gaps(required, route) == [
        CapabilityGap("reasoning", Capability.NO),
        CapabilityGap("image_input", Capability.UNKNOWN),
        CapabilityGap("minimum_context_tokens", Capability.NO),
    ]
    assert capability_gaps(required, replace(route, context_tokens=None))[-1] == CapabilityGap(
        "minimum_context_tokens", Capability.UNKNOWN
    )
