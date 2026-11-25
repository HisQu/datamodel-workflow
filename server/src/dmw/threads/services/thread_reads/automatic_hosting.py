"""Where a Thread runs without asking (F55, decided 27 Oct after lunch), decided here alone
(BA12-02, H-03): on the connector and route the person last ran a Thread on, or else on the
only ready one; with several and none used before, or a route that lacks what the Thread's
turns need, the person chooses. A route the Thread already has, such as one its start chose
(F106), is kept: only a connector that offers it is taken, the one the person named, else the
remembered one, else the only one.

The whole choice is made here: the route, which must run every turn the Thread asks for
(`RouteOptions`, the same check as preparing a turn); the permission profile the connector
offers for the Thread's steps (Q-81); the fallbacks without the route; and the default memory
tools off a route without tools (memory.md MEM-3). The web app asks for it before running
your own Thread or taking over another's, and a Thread that goes live without a route takes
it (`Hosting.attach`). The last host is kept per person on the server (`LastHostRecorder`),
so every browser decides alike.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, final

from dmw.threads.protocol.turns import AgentRoute
from dmw.threads.services.thread_reads.route_options import suggested_profile

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping, Sequence

    from dmw.kernel.ids import ConnectorId, ThreadId, UserId
    from dmw.kernel.refs import VersionRef
    from dmw.threads.domain.settings import ThreadSettings
    from dmw.threads.persistence.last_hosts import LastHost
    from dmw.threads.protocol.turns import TurnRoute
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_reads.route_options import (
        RouteOption,
        RouteOptionListing,
        RouteOptions,
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class AutomaticHost:
    connector_id: ConnectorId
    route: TurnRoute | None
    """`None`: no agent step is left to run, so it goes live with no route."""
    settings: ThreadSettings
    """The Thread's settings with this choice."""
    changes_settings: bool
    based_on_entry: int | None = None
    """A Thread's: the last entry of the settings the choice was made on, so a write of it is
    conditional on that entry (Sol on 44488c0f0, item 8); `None` for a start."""


@dataclass(frozen=True, slots=True)
class _Candidate:
    connector_id: ConnectorId
    option: RouteOption
    listing: RouteOptionListing


@final
class AutomaticHosting:
    __slots__ = ("_context", "_route_options")

    def __init__(self, context: ServiceContext, route_options: RouteOptions) -> None:
        self._context = context
        self._route_options = route_options

    async def for_actor(
        self, thread_id: ThreadId, actor: UserId, connector_id: ConnectorId | None = None
    ) -> AutomaticHost | None:
        """Where `actor` would run the Thread without asking, on one of their online
        connectors, or on `connector_id` alone when they named one; `None` when they choose."""
        view = (await self._context.runner.load(thread_id)).view

        async def listing(connector: ConnectorId) -> RouteOptionListing:
            return await self._route_options.for_thread(thread_id, connector, actor)

        host = await self._chosen(view.settings, listing, actor, self._online(actor, connector_id))
        return None if host is None else replace(host, based_on_entry=view.last_number)

    async def for_start(
        self, *, workflow: VersionRef, content_version: str, settings: ThreadSettings, actor: UserId
    ) -> AutomaticHost | None:
        """The same choice before a Thread exists (F106, TR-A2-04): where a start of
        `workflow` at `content_version` with `settings` would run without asking, so the
        start form begins from the choice hosting would make."""

        async def listing(connector: ConnectorId) -> RouteOptionListing:
            return await self._route_options.for_start(
                workflow=workflow,
                content_version=content_version,
                settings=settings,
                connector_id=connector,
                actor=actor,
            )

        return await self._chosen(settings, listing, actor, self._online(actor, None))

    def _online(self, actor: UserId, connector_id: ConnectorId | None) -> list[ConnectorId]:
        return sorted(
            (
                connector.connector_id
                for connector in self._context.presence.online_of(actor)
                if connector_id is None or connector.connector_id == connector_id
            ),
            key=str,
        )

    async def settings_on(
        self, thread_id: ThreadId, connector_id: ConnectorId, actor: UserId
    ) -> ThreadSettings | None:
        """The Thread's settings for going live on `connector_id` with no route chosen: the
        automatic choice there; `None` when the host chooses or nothing changes."""
        settings = (await self._context.runner.load(thread_id)).view.settings

        async def listing(connector: ConnectorId) -> RouteOptionListing:
            return await self._route_options.for_thread(thread_id, connector, actor)

        host = await self._chosen(settings, listing, actor, (connector_id,))
        return host.settings if host is not None and host.changes_settings else None

    async def _chosen(
        self,
        settings: ThreadSettings,
        listing_of: Callable[[ConnectorId], Awaitable[RouteOptionListing]],
        actor: UserId,
        connectors: Sequence[ConnectorId],
    ) -> AutomaticHost | None:
        last = await self._context.storage.last_hosts.find(actor)
        listings = {connector_id: await listing_of(connector_id) for connector_id in connectors}
        if any(listing.needs_route for listing in listings.values()):
            return self._with_route(settings, last, listings)
        # No agent step left to run: the PC is the last one, with an LLM or without (Sol R3
        # S3), else the only one, whatever LLMs it has, the Thread's own route included (Sol
        # R2 S5); a route the usual rules find there still serves replies, else none.
        last_pc = await self._context.storage.last_hosts.find_pc(actor)
        connector_id = (
            last_pc if last_pc in listings else next(iter(listings)) if len(listings) == 1 else None
        )
        if connector_id is None:
            return None
        listing = listings[connector_id]
        return self._with_route(settings, last, {connector_id: listing}) or self._host(
            settings, settings.permission_profile, connector_id, listing, None
        )

    def _with_route(
        self,
        settings: ThreadSettings,
        last: LastHost | None,
        listings: Mapping[ConnectorId, RouteOptionListing],
    ) -> AutomaticHost | None:
        """The last host if its route runs every turn, else the only ready route that does;
        `None` when the person chooses."""
        # The route options name routes without a reasoning effort.
        kept = (
            None
            if settings.route is None
            else settings.route.model_copy(update={"reasoning_effort": None})
            if isinstance(settings.route, AgentRoute)
            else settings.route
        )
        remembered: _Candidate | None = None
        ready: list[_Candidate] = []
        for connector_id, listing in listings.items():
            models_per_api_route = Counter(
                option.route.route_id
                for option in listing.options
                if option.route.kind == "api_key"
            )
            # Whether a route fits, the default reply tools included, is the route options'.
            for option in listing.options:
                if not option.runs_every_turn:
                    continue
                candidate = _Candidate(connector_id, option, listing)
                if kept is not None:
                    if option.route == kept:
                        ready.append(candidate)
                        if last is not None and last.connector_id == connector_id:
                            remembered = candidate
                    continue
                if last is not None and (last.connector_id, last.route) == (
                    connector_id,
                    option.route,
                ):
                    remembered = candidate
                # An agent runs its own default model; an API route only when it offers one.
                if (
                    option.route.model_id is None
                    if option.route.kind == "agent"
                    else models_per_api_route[option.route.route_id] == 1
                ):
                    ready.append(candidate)
        if remembered is None and len(ready) != 1:
            return None
        chosen = remembered if remembered is not None else ready[0]
        profile = (
            last.permission_profile
            if remembered is not None and last is not None
            else settings.permission_profile
        )
        return self._host(settings, profile, chosen.connector_id, chosen.listing, chosen.option)

    def _host(
        self,
        settings: ThreadSettings,
        profile: str,
        connector_id: ConnectorId,
        listing: RouteOptionListing,
        option: RouteOption | None,
    ) -> AutomaticHost:
        """The choice of `connector_id` with `option`'s route, or with no route when `option`
        is `None`, the Thread's own route kept as its setting: the profile its steps need and
        the default reply tools off a route without tools."""
        route = (
            None
            if option is None
            else settings.route
            if settings.route is not None
            else option.route
        )
        drops_tools = option is not None and option.drops_default_reply_tools
        with_choice = settings.model_copy(
            update={
                "route": settings.route if option is None else route,
                "permission_profile": suggested_profile(
                    listing.permission_profiles, profile, listing.workspace_file_steps
                ),
                "fallback_routes": tuple(
                    fallback for fallback in settings.fallback_routes if fallback != route
                ),
                "reply_tools": (
                    settings.reply_tools.model_copy(update={"dmw": []})
                    if drops_tools
                    else settings.reply_tools
                ),
            }
        )
        return AutomaticHost(
            connector_id=connector_id,
            route=route,
            settings=with_choice,
            changes_settings=with_choice != settings,
        )
