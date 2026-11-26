"""F55 decided by the server alone (BA12-02, H-03): where a Thread runs without asking, the
whole choice: the last host if its route runs every turn, else the only ready route that
does; the permission profile the Thread's steps need (Q-81); the default memory tools off a
route without tools (MEM-3). Pure, over fictional route options, connectors and last hosts;
the cases the batch-12 audit found the browser and the server deciding differently first."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.kernel.ids import ConnectorId, ItemId, ThreadId, UserId
from dmw.kernel.refs import VersionRef
from dmw.threads import AgentRoute, ApiKeyRoute, TurnTools
from dmw.threads.domain.entries import (
    EntryKind,
    HostingChange,
    HostingChangedPayload,
    HostingReason,
)
from dmw.threads.persistence.last_hosts import LastHost
from dmw.threads.protocol.capabilities import ItemToolsWorkspace
from dmw.threads.services.thread_actions.last_hosts import chooses_a_host
from dmw.threads.services.thread_reads.automatic_hosting import AutomaticHosting
from dmw.threads.services.thread_reads.route_options import (
    RouteOption,
    RouteOptionListing,
    RouteOptions,
    TurnFit,
    suggested_profile,
)
from tests.threads.log_builder import settings as fictional_settings

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.threads.capabilities.matching import RequirementEvaluation
    from dmw.threads.capabilities.resolution import RouteCapabilities
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.settings import ThreadSettings
    from dmw.threads.protocol.capabilities import ProfileReport
    from dmw.threads.protocol.turns import TurnRoute
    from dmw.threads.services.dependencies import ServiceContext

THREAD: Final = ThreadId.generate()
PERSON: Final = UserId.generate()
OFFICE_PC, LAPTOP = sorted((ConnectorId.generate(), ConnectorId.generate()), key=str)
FITS: Final = AgentRoute(kind="agent", agent_id="fits", model_id=None)
LACKS: Final = AgentRoute(kind="agent", agent_id="lacks", model_id=None)
TEXT_ONLY: Final = ApiKeyRoute(kind="api_key", route_id="fictional", model_id="text-only-1")
DEFAULT_TOOLS: Final = ("search_memories", "read_memories")


def _evaluation(capability: str, *, met: bool) -> RequirementEvaluation:
    return cast(
        "RequirementEvaluation", SimpleNamespace(capability=capability, met=met, blocks=not met)
    )


def _option(
    route: TurnRoute,
    *,
    reply_has_tools: bool = True,
    step_fits: bool = True,
    drops_default_reply_tools: bool = False,
) -> RouteOption:
    """As the route options give it: where the default reply tools come off, the replies'
    fit is without them."""
    reply = TurnFit(
        step_key=None,
        evaluations=(_evaluation("text", met=True), _evaluation("tools", met=reply_has_tools)),
    )
    step = TurnFit(step_key="annotate", evaluations=(_evaluation("vision", met=step_fits),))
    return RouteOption(
        route=route,
        capabilities=cast("RouteCapabilities", SimpleNamespace(available=True)),
        fits=(reply, step),
        drops_default_reply_tools=drops_default_reply_tools,
    )


def _profile(name: str, workspace: ItemToolsWorkspace) -> ProfileReport:
    return cast("ProfileReport", SimpleNamespace(name=name, item_tools_workspace=workspace))


LOCKED: Final = _profile("locked", ItemToolsWorkspace.NONE)
REVIEWED: Final = _profile("reviewed", ItemToolsWorkspace.READ)


def _listing(*options: RouteOption, workspace_file_steps: Sequence[str] = ()) -> RouteOptionListing:
    return RouteOptionListing(
        options=options,
        report_received_at=None,
        overrides_used=(),
        workspace_file_steps=tuple(workspace_file_steps),
        permission_profiles=(LOCKED, REVIEWED),
    )


def _hosting(
    listings: Mapping[ConnectorId, RouteOptionListing],
    *,
    last: LastHost | None = None,
    last_pc: ConnectorId | None = None,
    settings: ThreadSettings | None = None,
) -> AutomaticHosting:
    current = settings if settings is not None else _settings()

    async def load(thread_id: ThreadId) -> object:
        assert thread_id == THREAD
        return SimpleNamespace(view=SimpleNamespace(settings=current, last_number=1))

    async def find(user_id: UserId) -> LastHost | None:
        assert user_id == PERSON
        return last

    async def find_pc(user_id: UserId) -> ConnectorId | None:
        assert user_id == PERSON
        return last_pc

    async def for_thread(
        thread_id: ThreadId, connector_id: ConnectorId, actor: UserId
    ) -> RouteOptionListing:
        assert (thread_id, actor) == (THREAD, PERSON)
        return listings[connector_id]

    context = SimpleNamespace(
        runner=SimpleNamespace(load=load),
        storage=SimpleNamespace(last_hosts=SimpleNamespace(find=find, find_pc=find_pc)),
        presence=SimpleNamespace(
            online_of=lambda _: [SimpleNamespace(connector_id=c) for c in listings]
        ),
        policy=SimpleNamespace(default_reply_tools=DEFAULT_TOOLS),
    )

    async def for_start(
        *, connector_id: ConnectorId, actor: UserId, **_: object
    ) -> RouteOptionListing:
        assert actor == PERSON
        return listings[connector_id]

    return AutomaticHosting(
        cast("ServiceContext", context),
        cast("RouteOptions", SimpleNamespace(for_thread=for_thread, for_start=for_start)),
    )


def _settings(*, reply_tools: Sequence[str] = ()) -> ThreadSettings:
    return fictional_settings().model_copy(
        update={
            "route": None,
            "permission_profile": "locked",
            "reply_tools": TurnTools(dmw=list(reply_tools), skill_servers=[], agent_skills=[]),
        }
    )


@pytest.mark.asyncio
async def test_two_ready_agents_one_of_which_fits_run_on_the_one_that_fits() -> None:
    """Audit witness 1: the browser counted ready routes before checking the Thread's needs
    and asked; the one owner checks the needs first."""
    hosting = _hosting({OFFICE_PC: _listing(_option(FITS), _option(LACKS, step_fits=False))})

    host = await hosting.for_actor(THREAD, PERSON)

    assert host is not None
    assert (host.connector_id, host.route, host.settings.route) == (OFFICE_PC, FITS, FITS)


@pytest.mark.asyncio
async def test_a_step_that_asks_for_a_workspace_file_gets_a_profile_that_opens_it() -> None:
    """Audit witness 2: the server kept `locked`, under which the connector refuses the
    workspace file; the choice now includes the profile the hosting form would suggest."""
    listing = _listing(_option(FITS), workspace_file_steps=("choose_document",))

    host = await _hosting({OFFICE_PC: listing}).for_actor(THREAD, PERSON)
    on_connector = await _hosting({OFFICE_PC: listing}).settings_on(THREAD, OFFICE_PC, PERSON)

    assert host is not None
    assert host.settings.permission_profile == "reviewed"
    assert on_connector is not None
    assert on_connector.permission_profile == "reviewed"


@pytest.mark.asyncio
async def test_the_last_host_wins_among_several_ready_routes_with_its_profile() -> None:
    listings = {OFFICE_PC: _listing(_option(FITS)), LAPTOP: _listing(_option(TEXT_ONLY))}
    last = LastHost(connector_id=LAPTOP, route=TEXT_ONLY, permission_profile="reviewed")

    assert await _hosting(listings).for_actor(THREAD, PERSON) is None
    host = await _hosting(listings, last=last).for_actor(THREAD, PERSON)

    assert host is not None
    assert (host.connector_id, host.route) == (LAPTOP, TEXT_ONLY)
    assert host.settings.permission_profile == "reviewed"


@pytest.mark.asyncio
async def test_a_last_host_that_no_longer_fits_leaves_the_only_ready_route() -> None:
    lacking = _listing(_option(FITS), _option(LACKS, step_fits=False))
    last = LastHost(connector_id=OFFICE_PC, route=LACKS, permission_profile="reviewed")

    host = await _hosting({OFFICE_PC: lacking}, last=last).for_actor(THREAD, PERSON)

    assert host is not None
    assert (host.route, host.settings.permission_profile) == (FITS, "locked")


@pytest.mark.asyncio
async def test_the_default_reply_tools_come_off_where_the_route_options_say() -> None:
    """Spec: Sol round 3 R3: whether a route fits, the default reply tools included, is the
    route options' answer alone; hosting takes the tools off where they say so."""
    drops = _listing(_option(TEXT_ONLY, drops_default_reply_tools=True))
    lacks = _listing(_option(TEXT_ONLY, reply_has_tools=False))
    defaults = _settings(reply_tools=DEFAULT_TOOLS)

    dropped = await _hosting({OFFICE_PC: drops}, settings=defaults).for_actor(THREAD, PERSON)
    refused = await _hosting({OFFICE_PC: lacks}, settings=defaults).for_actor(THREAD, PERSON)

    assert dropped is not None
    assert dropped.settings.reply_tools.dmw == []
    assert refused is None, "a reply that lacks tools it keeps blocks the route"


@pytest.mark.asyncio
async def test_with_no_agent_step_left_a_thread_goes_live_on_its_pc_without_a_route() -> None:
    """Spec: the orchestrator's finding on start-route-choice: tool and person steps run
    without an LLM, so the PC is the remembered or the only one, whatever LLMs it has (Sol
    R1 S1); replies still need a route, so one the usual rules find on that PC is kept."""
    no_agent = RouteOptionListing(
        options=(), report_received_at=None, overrides_used=(), needs_route=False
    )
    with_agent = RouteOptionListing(options=(), report_received_at=None, overrides_used=())

    host = await _hosting({OFFICE_PC: no_agent}).for_actor(THREAD, PERSON)
    stuck = await _hosting({OFFICE_PC: with_agent}).for_actor(THREAD, PERSON)
    fits = await _hosting(
        {
            OFFICE_PC: RouteOptionListing(
                options=(_option(FITS),),
                report_received_at=None,
                overrides_used=(),
                needs_route=False,
            )
        }
    ).for_actor(THREAD, PERSON)

    assert host is not None
    assert (host.connector_id, host.route, host.settings.route) == (OFFICE_PC, None, None)
    assert stuck is None
    assert fits is not None
    assert fits.route == FITS

    elsewhere = RouteOptionListing(
        options=(_option(FITS),), report_received_at=None, overrides_used=(), needs_route=False
    )
    remembered = await _hosting({OFFICE_PC: elsewhere, LAPTOP: no_agent}, last_pc=LAPTOP).for_actor(
        THREAD, PERSON
    )
    assert remembered is not None
    assert (remembered.connector_id, remembered.route) == (LAPTOP, None)

    # Its agent steps done on the office PC, the Thread keeps that route as its setting; a PC
    # without that LLM still runs its tool steps (Sol R2 S5).
    kept_route = _settings().model_copy(update={"route": FITS})
    away = await _hosting({LAPTOP: no_agent}, settings=kept_route).for_actor(THREAD, PERSON)
    assert away is not None
    assert (away.connector_id, away.route, away.settings.route) == (LAPTOP, None, FITS)


@pytest.mark.asyncio
async def test_an_agent_with_a_chosen_model_is_no_automatic_route_unless_it_was_the_last() -> None:
    chosen_model = AgentRoute(kind="agent", agent_id="fits", model_id="m")
    listing = _listing(_option(FITS), _option(chosen_model))
    last = LastHost(connector_id=OFFICE_PC, route=chosen_model, permission_profile="locked")

    plain = await _hosting({OFFICE_PC: listing}).for_actor(THREAD, PERSON)
    remembered = await _hosting({OFFICE_PC: listing}, last=last).for_actor(THREAD, PERSON)

    assert plain is not None
    assert plain.route == FITS
    assert remembered is not None
    assert remembered.route == chosen_model


@pytest.mark.asyncio
async def test_a_choice_that_changes_nothing_says_so() -> None:
    unchanged = _settings().model_copy(update={"route": FITS})
    hosting = _hosting({OFFICE_PC: _listing(_option(FITS))}, settings=unchanged)

    host = await hosting.for_actor(THREAD, PERSON)

    assert host is not None
    assert not host.changes_settings
    assert await hosting.settings_on(THREAD, OFFICE_PC, PERSON) is None


@pytest.mark.asyncio
async def test_a_route_its_start_chose_is_kept_with_its_effort_on_a_pc_that_offers_it() -> None:
    """Spec: F106 with TR-A2-04: the LLM a start chose runs the first agent step; automatic
    hosting only finds a PC that offers it, never another route."""
    chosen = AgentRoute(kind="agent", agent_id="fits", model_id="m", reasoning_effort="high")
    offered = AgentRoute(kind="agent", agent_id="fits", model_id="m")
    listings = {
        OFFICE_PC: _listing(_option(FITS), _option(offered)),
        LAPTOP: _listing(_option(FITS)),
    }
    last = LastHost(connector_id=LAPTOP, route=FITS, permission_profile="locked")
    started = _settings().model_copy(update={"route": chosen})

    host = await _hosting(listings, last=last, settings=started).for_actor(THREAD, PERSON)

    assert host is not None
    assert (host.connector_id, host.route, host.settings.route) == (OFFICE_PC, chosen, chosen)


@pytest.mark.asyncio
async def test_a_named_pc_settles_which_of_several_offering_the_chosen_route_runs_it() -> None:
    started = _settings().model_copy(update={"route": FITS})
    listings = {OFFICE_PC: _listing(_option(FITS)), LAPTOP: _listing(_option(FITS))}

    unnamed = await _hosting(listings, settings=started).for_actor(THREAD, PERSON)
    named = await _hosting(listings, settings=started).for_actor(THREAD, PERSON, LAPTOP)

    assert unnamed is None, "two PCs offer it and none was used last: the person chooses"
    assert named is not None
    assert (named.connector_id, named.route) == (LAPTOP, FITS)


@pytest.mark.asyncio
async def test_a_start_begins_from_the_choice_hosting_would_make() -> None:
    """Spec: Sol round 3 R1: the start form's first LLM is automatic hosting's choice, one
    owner: of two ready agents, the one that fits the Workflow, not merely the first."""
    hosting = _hosting({OFFICE_PC: _listing(_option(LACKS, step_fits=False), _option(FITS))})

    host = await hosting.for_start(
        workflow=VersionRef.parse(f"{ItemId.generate()}@{'a' * 40}"),
        content_version=f"{ItemId.generate()}@{'b' * 40}",
        settings=_settings(),
        actor=PERSON,
    )

    assert host is not None
    assert (host.connector_id, host.route) == (OFFICE_PC, FITS)


def test_the_profile_suggestion_keeps_the_threads_own_unless_a_step_needs_the_workspace() -> None:
    profiles = (LOCKED, REVIEWED)
    assert suggested_profile(profiles, "locked", ()) == "locked"
    assert suggested_profile(profiles, "locked", ("choose_document",)) == "reviewed"
    assert suggested_profile((LOCKED,), "locked", ("choose_document",)) == "locked"
    assert suggested_profile(profiles, "gone", ()) == "locked"
    assert suggested_profile((), "gone", ()) == "gone"


def _entry(kind: EntryKind, payload: object = None) -> ThreadEntry:
    return cast("ThreadEntry", SimpleNamespace(kind=kind, payload=payload))


def test_only_a_persons_step_that_may_leave_the_thread_running_makes_a_last_host() -> None:
    def went_live(reason: HostingReason) -> ThreadEntry:
        payload = HostingChangedPayload(
            kind="hosting_changed",
            change=HostingChange.WENT_LIVE,
            connector_id=str(OFFICE_PC),
            reason=reason,
        )
        return _entry(EntryKind.HOSTING_CHANGED, payload)

    assert chooses_a_host(went_live(HostingReason.ATTACHED))
    assert chooses_a_host(_entry(EntryKind.SETTINGS_CHANGED))
    assert chooses_a_host(_entry(EntryKind.HOST_CHANGED))
    assert not chooses_a_host(went_live(HostingReason.CONNECTOR_RETURNED))
    assert not chooses_a_host(_entry(EntryKind.MESSAGE))
