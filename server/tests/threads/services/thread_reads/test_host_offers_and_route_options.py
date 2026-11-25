"""Host offers as their recipient finds them (Q-60), and which of a connector's routes can
run a Thread's turns before it goes live (Q-63): what no fact or override says stays
unknown and counts as a gap. Fictional people, devices and texts only."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, HostOfferId, ThreadId, UserId
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from dmw.threads import (
    AgentRoute,
    CapabilityReport,
    CapabilitySource,
    RequirementOutcome,
    RouteUnavailability,
)
from dmw.threads.memories import MEMORY_REPLY_TOOLS
from dmw.threads.persistence.last_hosts import LastHost
from tests.content.mongo_support import mongo_test_settings
from tests.threads.fictional_threads import AGENT_ID, capability_report
from tests.threads.hub_support import connected
from tests.threads.support import threads_settings_toml

if TYPE_CHECKING:
    from datetime import datetime
    from pathlib import Path

    from dmw.kernel.config import DmwSettings
    from dmw.threads import LoadedThread, PersonalMemoryPolicyName, StoredHostOffer
    from tests.threads.support import World

pytestmark = pytest.mark.mongo_integration

UNLISTED_AGENT: Final = "unlisted"
APPROVED_WITHIN: Final = 30.0
"""Far above a hand-off's few writes; a hand-off waiting on its own lock never returns."""


@pytest.fixture
def threads_settings(tmp_path: Path) -> DmwSettings:
    """The `world` fixture over a `test_gaps2_` database."""
    return mongo_test_settings(
        tmp_path,
        extra_configuration=threads_settings_toml(),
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


@pytest.mark.asyncio
async def test_the_host_a_person_last_ran_on_is_kept_by_the_server_and_chosen_next(
    world: World,
) -> None:
    """BA12-02: going live makes the connector, route and profile the person's last host,
    kept on the server, not in a browser; the next Thread's automatic host is that one."""
    first = await _start(world)
    async with connected(world):
        await world.threads.hosting.attach(first.thread.thread_id, world.connector_id, world.host)
        last = await world.threads.storage.last_hosts.find(world.host)
        second = await world.threads.starts.start(
            project_id=world.project_id,
            title="The next fictional Thread",
            workflow=None,
            bindings=world.bindings,
            settings=world.settings().model_copy(update={"route": None}),
            actor=world.host,
            client_key="next",
        )
        host = await world.threads.automatic_hosting.for_actor(second.thread.thread_id, world.host)
    assert last == LastHost(
        connector_id=world.connector_id,
        route=AgentRoute(kind="agent", agent_id=AGENT_ID, model_id=None),
        permission_profile=world.settings().permission_profile,
    )
    assert host is not None
    assert (host.connector_id, host.settings.route) == (world.connector_id, last.route)
    # Sol on 44488c0f0, item 8: the choice names the entry its settings were read at.
    assert host.based_on_entry == second.view.last_number
    assert await world.threads.storage.last_hosts.find(UserId.generate()) is None


@pytest.mark.asyncio
async def test_the_later_entry_stays_the_last_host_whichever_observation_lands_last(
    world: World,
) -> None:
    """Sol round 1, S3, and BA14-01: the record of the later entry stays, in either order of
    arrival. The clock gives milliseconds, so two entries may share one: then the later entry
    of a Thread wins (a hand-off, then the taker's settings), two Threads tie the same way
    every time, and an earlier entry noticed late never overwrites a later one."""
    route = AgentRoute(kind="agent", agent_id=AGENT_ID, model_id=None)
    old = LastHost(connector_id=world.connector_id, route=route, permission_profile="old-host")
    new = LastHost(connector_id=ConnectorId.generate(), route=route, permission_profile="new")
    last_hosts = world.threads.storage.last_hosts
    now = world.clock.now()
    thread, first, second = ThreadId.generate(), ThreadId.generate(), ThreadId.generate()

    def at_entry(thread_id: ThreadId, number: int) -> ThreadEntryRef:
        return ThreadEntryRef(thread_id=thread_id, entry_number=number)

    async def last_after(*observations: tuple[LastHost, datetime, ThreadEntryRef]) -> LastHost:
        person = UserId.generate()
        for last, at, entry in observations:
            await last_hosts.save(person, last, at=at, entry=entry)
        found = await last_hosts.find(person)
        assert found is not None
        return found

    handed, set_by_taker = (old, now, at_entry(thread, 4)), (new, now, at_entry(thread, 5))
    assert await last_after(handed, set_by_taker) == new, "same millisecond, in order"
    assert await last_after(set_by_taker, handed) == new, "same millisecond, reordered"
    in_first = (old, now, at_entry(first, 9))
    in_second = (new, now, at_entry(second, 2))
    tie = await last_after(in_first, in_second)
    assert await last_after(in_second, in_first) == tie, "two Threads tie the same way"
    later = (new, now + timedelta(seconds=1), at_entry(first, 1))
    late_but_earlier = (old, now, at_entry(second, 99))
    assert await last_after(later, late_but_earlier) == new, "a late, earlier entry"
    assert await last_after(late_but_earlier, later) == new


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


@pytest.mark.asyncio
async def test_take_over_asks_the_host_who_approves_declines_or_lets_it_expire(
    world: World,
) -> None:
    """F55: a participant asks for the host role of an open Thread, saved or live; the request
    waits in the host's inbox (Q-60), and the host's approval runs T-9's hand-off onto the
    asker's connector, with the asker's settings. An approval on a log that moved on fails and
    leaves the request to be approved again. A closed Thread is forked instead."""
    offers = world.threads.offers
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Take over the fictional conversation",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="take-over",
    )
    thread_id = loaded.thread.thread_id
    asker = UserId.generate()
    asker_connector = ConnectorId.generate()
    world.identity.connectors[asker_connector] = asker

    asked_with = world.settings().model_copy(update={"permission_profile": "asker-profile"})

    async def ask() -> StoredHostOffer:
        return await offers.request_host(
            thread_id, connector_id=asker_connector, settings=asked_with, actor=asker
        )

    async with connected(world), connected(world, connector_id=asker_connector):
        on_saved = await ask()
        await offers.withdraw(_key(on_saved), asker)
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)

        declined = await ask()
        assert str((await ask()).offer_id) == str(declined.offer_id), "asking again: the same"
        assert await _open_to(world, world.host) == [str(declined.offer_id)], "the host's inbox"
        assert await _open_to(world, asker) == []
        mine = await offers.open_offers_of_thread(thread_id, asker)
        assert [str(offer.offer_id) for offer in mine] == [str(declined.offer_id)]
        with pytest.raises(DmwError) as not_theirs:
            await offers.decline(_key(declined), asker)
        assert not_theirs.value.code is ErrorCode.RESOURCE_NOT_FOUND, "the host decides"
        await offers.decline(_key(declined), world.host)
        assert await _open_to(world, world.host) == []

        withdrawn = await ask()
        await offers.withdraw(_key(withdrawn), asker)
        assert await _open_to(world, world.host) == []

        approved = await ask()
        overview = await world.threads.reads.overview(thread_id)
        last = overview.loaded.view.last_number
        with pytest.raises(DmwError) as moved_on:
            await offers.approve(_key(approved), expected_last_entry=last - 1, actor=world.host)
        assert moved_on.value.code is ErrorCode.THREAD_LOG_CONFLICT
        assert await _open_to(world, world.host) == [str(approved.offer_id)], "still to decide"
        # Sol r3 R3-1 (F162): the hand-off writes the asker's settings while it holds the
        # Thread; the approval returns, and nothing it holds waits for itself.
        async with asyncio.timeout(APPROVED_WITHIN):
            handed = await offers.approve(
                _key(approved), expected_last_entry=last, actor=world.host
            )
    assert handed.view.host == str(asker)
    assert handed.view.settings.permission_profile == "asker-profile", "the asker's settings"
    assert await _open_to(world, world.host) == []

    # Unanswered, a request leaves the host's inbox at its expiry; the asker is offered a fork.
    other = await world.threads.starts.start(
        project_id=world.project_id,
        title="Ask and wait",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="ask-and-wait",
    )
    async with connected(world), connected(world, connector_id=asker_connector):
        await world.threads.hosting.attach(other.thread.thread_id, world.connector_id, world.host)
        waiting = await offers.request_host(
            other.thread.thread_id, connector_id=asker_connector, settings=None, actor=asker
        )
    assert await _open_to(world, world.host) == [str(waiting.offer_id)]
    world.clock.advance(timedelta(minutes=10, seconds=1))
    assert await _open_to(world, world.host) == []
    assert await offers.open_offers_of_thread(other.thread.thread_id, asker) == []


@pytest.mark.asyncio
async def test_an_approved_request_sets_the_askers_settings_before_anything_runs(
    world: World,
) -> None:
    """F55: a saved Thread with a message waiting for the agent; once its host approves the
    request, the asker's settings follow `host_changed` before any turn is requested, so the
    first turn runs on the asker's route and profile, never the old host's."""
    offers = world.threads.offers
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Pending work for the fictional agent",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="pending-work",
    )
    thread_id = loaded.thread.thread_id
    await world.threads.conversation.append_message(
        thread_id,
        text="Who petitioned for the benefice in Sonstwo?",
        mentions=(),
        client_key="pending-ask",
        actor=world.host,
    )
    asker = UserId.generate()
    asker_connector = ConnectorId.generate()
    world.identity.connectors[asker_connector] = asker
    asked_with = world.settings().model_copy(update={"permission_profile": "asker-profile"})
    async with connected(world, connector_id=asker_connector):
        request = await offers.request_host(
            thread_id, connector_id=asker_connector, settings=asked_with, actor=asker
        )
        overview = await world.threads.reads.overview(thread_id)
        await offers.approve(
            _key(request), expected_last_entry=overview.loaded.view.last_number, actor=world.host
        )
        entries = await world.threads.reads.entries(thread_id, after=0, limit=200)
    kinds = [entry.kind.value for entry in entries]
    handed_over = kinds.index("host_changed")
    assert kinds[handed_over + 1] == "settings_changed", kinds


@pytest.mark.asyncio
async def test_an_accepted_offer_sets_the_takers_settings_before_anything_runs(
    world: World,
) -> None:
    """T-9, F55 (Sol audit at 18dcf7e58, item 1): the taker accepts with the route and profile
    they chose, in one step; a message waiting for the agent then runs with them, never the
    previous host's. Settings that would not be kept refuse the acceptance and write nothing."""
    offers = world.threads.offers
    loaded = await _start(world)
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
                _key(offer),
                connector_id=taker_connector,
                expected_last_entry=last,
                actor=taker,
                settings=unusable,
            )
        assert refused.value.code is ErrorCode.INVALID_VALUE
        assert await _open_to(world, taker) == [str(offer.offer_id)], "nothing was decided"
        async with asyncio.timeout(APPROVED_WITHIN):
            taken = await offers.accept(
                _key(offer),
                connector_id=taker_connector,
                expected_last_entry=last,
                actor=taker,
                settings=chosen,
            )
        entries = await world.threads.reads.entries(thread_id, after=0, limit=200)
    assert taken.view.host == str(taker)
    assert taken.view.settings.permission_profile == "taker-profile"
    kinds = [entry.kind.value for entry in entries]
    handed_over = kinds.index("host_changed")
    assert kinds[handed_over + 1] == "settings_changed", kinds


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
    # Facts are the reporting route's own: the listed agent's say nothing about this one.
    return CapabilityReport.model_validate({**report, "agents": [*agents, unlisted]})


@pytest.mark.asyncio
async def test_route_options_name_what_each_turn_lacks_and_warn_on_unknown(
    world: World,
) -> None:
    loaded = await _start(world)
    thread_id = loaded.thread.thread_id
    options = world.threads.route_options
    before = await options.for_thread(thread_id, world.connector_id, world.host)
    assert before.options == (), "nothing before the first report"
    assert before.workspace_file_steps == (), "no step of this Workflow asks for a workspace file"
    await world.threads.storage.reports.store(
        world.connector_id, world.host, _report_with_unlisted_agent(), world.clock.now()
    )

    by_route = {
        (option.route.agent_id, option.route.model_id): option
        for option in (await options.for_thread(thread_id, world.connector_id, world.host)).options
        if isinstance(option.route, AgentRoute)
    }
    assert set(by_route) == {(AGENT_ID, None), (AGENT_ID, "fake-model-a"), (UNLISTED_AGENT, None)}
    known = by_route[(AGENT_ID, "fake-model-a")]
    assert known.runs_every_turn
    assert [fit.step_key for fit in known.fits] == [None, "annotate"], "reply turns, then steps"
    context = known.capabilities.resolved("context_tokens")
    assert context is not None
    assert context.decided is not None
    assert (context.value, context.decided.source) == (200_000, CapabilitySource.OVERRIDE_HOST)
    tools = known.capabilities.resolved("tools")
    assert tools is not None
    assert tools.decided is not None
    assert tools.decided.source is CapabilitySource.REPORTED
    unknown = by_route[(UNLISTED_AGENT, None)]
    assert unknown.capabilities.available
    assert unknown.capabilities.resolved("tools") is None, "it reported no facts"
    assert unknown.runs_every_turn, "unknown capabilities warn, they do not block (D17)"
    annotate = next(fit for fit in unknown.fits if fit.step_key == "annotate")
    assert {(gap.capability, gap.outcome) for gap in annotate.gaps} == {
        ("text", RequirementOutcome.UNKNOWN),
        ("tools", RequirementOutcome.UNKNOWN),
        ("context_tokens", RequirementOutcome.UNKNOWN),
    }

    with pytest.raises(DmwError) as foreign:
        await options.for_thread(thread_id, world.connector_id, UserId.generate())
    assert foreign.value.code is ErrorCode.RESOURCE_NOT_FOUND

    # One agent step's own route is matched with that step's requirements alone (F106).
    step_only = await options.for_thread(
        thread_id, world.connector_id, world.host, step_key="annotate"
    )
    assert {tuple(fit.step_key for fit in option.fits) for option in step_only.options} == {
        ("annotate",)
    }
    # Before a Thread exists, a start asks the same of its Workflow (F106, TR-A2-04).
    view = (await world.threads.runner.load(thread_id)).view
    assert view.workflow is not None
    for_start = await options.for_start(
        workflow=VersionRef.parse(view.workflow),
        content_version=view.bindings.content_version,
        settings=view.settings,
        connector_id=world.connector_id,
        actor=world.host,
    )
    by_thread = await options.for_thread(thread_id, world.connector_id, world.host)
    assert [
        (option.route, [fit.step_key for fit in option.fits]) for option in for_start.options
    ] == [(option.route, [fit.step_key for fit in option.fits]) for option in by_thread.options]
    with pytest.raises(DmwError) as no_agent_step:
        await options.for_thread(thread_id, world.connector_id, world.host, step_key="nothing")
    assert no_agent_step.value.code is ErrorCode.RESOURCE_NOT_FOUND


@pytest.mark.asyncio
async def test_the_chosen_route_is_answered_offered_or_not_as_dispatch_decides(
    world: World,
) -> None:
    """CP-11, SOT-06a: the options answer the chosen route too, offered or not, so the LLM
    choice reads C's verdict: an agent that lists no models is not refused an explicit one,
    and one that lists models is refused one it doesn't list."""
    await world.threads.storage.reports.store(
        world.connector_id, world.host, _report_with_unlisted_agent(), world.clock.now()
    )
    missing = RouteUnavailability.MODEL_UNAVAILABLE
    for agent_id, verdict in ((UNLISTED_AGENT, None), (AGENT_ID, missing)):
        chosen = AgentRoute(kind="agent", agent_id=agent_id, model_id="fictional-explicit")
        listing = await world.threads.route_options.for_start(
            workflow=world.workflow,
            content_version=world.bindings.content_version,
            settings=world.settings().model_copy(update={"route": chosen}),
            connector_id=world.connector_id,
            actor=world.host,
        )
        (option,) = [found for found in listing.options if found.route == chosen]
        assert option.capabilities.unavailable_reason is verdict


@pytest.mark.asyncio
@pytest.mark.parametrize("policy", ["keep", "confirm", "off"])
async def test_route_options_say_where_the_default_memory_tools_come_off(
    world: World, policy: PersonalMemoryPolicyName
) -> None:
    """Spec: MEM-3 with Q-63 and Sol round 3 R3: route options are the one place that decides
    whether a route fits. Reply tools that are only the default memory tools come off a route
    without tools, and its replies fit without them; other reply tools stay a gap."""
    # D-4: preparation and the picker use the same current personal preference.
    world.memory_permissions.personal_policies[world.host] = policy
    report = capability_report()
    facts = report["facts"]
    assert isinstance(facts, list)
    report["facts"] = [
        {**fact, "value": False} if isinstance(fact, dict) and fact["key"] == "tools" else fact
        for fact in facts
    ]
    await world.threads.storage.reports.store(
        world.connector_id, world.host, CapabilityReport.model_validate(report), world.clock.now()
    )
    loaded = await _start(world)
    view = (await world.threads.runner.load(loaded.thread.thread_id)).view
    assert view.workflow is not None
    workflow = VersionRef.parse(view.workflow)

    async def replies(dmw: list[str]) -> list[tuple[bool, frozenset[str]]]:
        settings = view.settings.model_copy(
            update={"reply_tools": view.settings.reply_tools.model_copy(update={"dmw": dmw})}
        )
        listing = await world.threads.route_options.for_start(
            workflow=workflow,
            content_version=view.bindings.content_version,
            settings=settings,
            connector_id=world.connector_id,
            actor=world.host,
        )
        assert listing.needs_route, "the annotation step is an agent step"
        return [
            (
                option.drops_default_reply_tools,
                frozenset(
                    gap.capability
                    for fit in option.fits
                    if fit.step_key is None
                    for gap in fit.gaps
                ),
            )
            for option in listing.options
        ]

    saving = policy != "off"
    default_fit = (False, frozenset({"tools"})) if saving else (True, frozenset())
    assert set(await replies(list(MEMORY_REPLY_TOOLS))) == {default_fit}
    assert set(await replies([*MEMORY_REPLY_TOOLS, "save_memory"])) == {default_fit}
    for frozen in ([], ["save_memory"]):
        assert set(await replies(frozen)) == {
            (False, frozenset({"tools"}) if saving else frozenset())
        }
    assert set(await replies(["read_source_text"])) == {(False, frozenset({"tools"}))}
