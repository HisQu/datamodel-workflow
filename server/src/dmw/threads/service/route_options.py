"""Which routes of a connector can run a Thread's turns, before it goes live (Q-63).

The same rule as preparation (T-4): each route the connector's latest report offers is
resolved against the capability manifest, then compared with what each turn the Thread's
default route would run requires: `reply` turns, and every agent step of its Workflow
without a route of its own. A capability the manifest does not know stays `unknown` and
counts as a gap (Q-45 option (a) as built), so the web app can name it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.preparation.capabilities import (
    capability_gaps,
    offered_routes,
    route_capabilities,
)
from dmw.threads.preparation.turn_builder import reply_capabilities

if TYPE_CHECKING:
    from dmw.content import RequiredCapabilities
    from dmw.kernel.ids import ConnectorId, ThreadId, UserId
    from dmw.threads.connector_hub.protocol.turns import TurnRoute
    from dmw.threads.preparation.capabilities import (
        CapabilityGap,
        CapabilityManifest,
        RouteCapabilities,
    )
    from dmw.threads.service.context import ServiceContext
    from dmw.threads.service.runner import LoadedThread


@dataclass(frozen=True, slots=True)
class TurnFit:
    """How one kind of turn fits a route: `step_key` `None` stands for `reply` turns."""

    step_key: str | None
    gaps: tuple[CapabilityGap, ...]


@dataclass(frozen=True, slots=True)
class RouteOption:
    route: TurnRoute
    capabilities: RouteCapabilities
    fits: tuple[TurnFit, ...]

    @property
    def runs_every_turn(self) -> bool:
        return self.capabilities.available and all(not fit.gaps for fit in self.fits)


@final
class RouteOptions:
    __slots__ = ("_context", "_manifest")

    def __init__(self, context: ServiceContext, manifest: CapabilityManifest) -> None:
        self._context = context
        self._manifest = manifest

    async def for_thread(
        self, thread_id: ThreadId, connector_id: ConnectorId, actor: UserId
    ) -> list[RouteOption]:
        """The routes `actor`'s connector offers, as the Thread's default route. Empty
        before the connector's first report."""
        stored = await self._context.storage.reports.find(connector_id)
        if stored is not None and stored.user_id != actor.value:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No connector of yours has this ID.",
                details={"resource_kind": "connector", "connector_id": str(connector_id)},
            )
        if stored is None:
            return []
        report = stored.capability_report()
        requirements = _default_route_requirements(await self._context.runner.load(thread_id))
        options: list[RouteOption] = []
        for route in offered_routes(report):
            capabilities = route_capabilities(route, report, self._manifest)
            options.append(
                RouteOption(
                    route=route,
                    capabilities=capabilities,
                    fits=tuple(
                        TurnFit(step_key, tuple(capability_gaps(required, capabilities)))
                        for step_key, required in requirements
                    ),
                )
            )
        return options


def _default_route_requirements(
    loaded: LoadedThread,
) -> list[tuple[str | None, RequiredCapabilities]]:
    settings = loaded.view.settings
    requirements: list[tuple[str | None, RequiredCapabilities]] = [
        (None, reply_capabilities(settings.reply_tools))
    ]
    if loaded.outline is not None:
        requirements.extend(
            (step.key, step.required_capabilities)
            for step in loaded.outline.steps
            if step.required_capabilities is not None and step.key not in settings.step_routes
        )
    return requirements
