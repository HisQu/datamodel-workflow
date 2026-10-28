"""Which routes of a connector can run a Thread's turns, before it goes live (Q-63;
capabilities.md CAP-3).

The same check as preparation (T-4): each route the connector's latest report offers is
resolved from its facts and the overrides of the Thread's bound content, then matched with
what each turn the Thread's default route would run requires: `reply` turns, and every
agent step of its Workflow without a route of its own. Every capability keeps its source,
so the web app can show where each fact came from. A gap is a requirement not met: one
known to fall short blocks the route, an unknown one is shown as a warning (D17).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.capabilities.resolution import offered_routes
from dmw.threads.preparation.turn_policy import reply_requirements

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.content.public.process import CapabilityRequirement
    from dmw.kernel.capability_vocabulary import CapabilityVocabulary
    from dmw.kernel.ids import ConnectorId, ThreadId, UserId
    from dmw.threads.capabilities.matching import RequirementEvaluation
    from dmw.threads.capabilities.resolution import RouteCapabilities
    from dmw.threads.capabilities.route_check import CapabilityChecker
    from dmw.threads.domain.settings import ThreadSettings
    from dmw.threads.protocol.turns import TurnRoute
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.turns.runner_parts import LoadedThread


@dataclass(frozen=True, slots=True)
class TurnFit:
    """How one kind of turn fits a route: `step_key` `None` stands for `reply` turns."""

    step_key: str | None
    evaluations: tuple[RequirementEvaluation, ...]

    @property
    def gaps(self) -> tuple[RequirementEvaluation, ...]:
        return tuple(evaluation for evaluation in self.evaluations if not evaluation.met)

    @property
    def blocked(self) -> bool:
        return any(evaluation.blocks for evaluation in self.evaluations)


@dataclass(frozen=True, slots=True)
class RouteOption:
    route: TurnRoute
    capabilities: RouteCapabilities
    fits: tuple[TurnFit, ...]

    @property
    def runs_every_turn(self) -> bool:
        """Available, and no turn lacks a capability it requires; unknown ones may remain."""
        return self.capabilities.available and not any(fit.blocked for fit in self.fits)


@dataclass(frozen=True, slots=True)
class RouteOptionListing:
    options: tuple[RouteOption, ...]
    report_received_at: datetime | None
    overrides_used: tuple[str, ...]
    """The override item versions of the bound content that the options consulted."""
    workspace_file_steps: tuple[str, ...] = ()
    """Steps of the Thread's Workflow that ask for a file in the host's workspace: the host
    needs a permission profile that opens it to tools (Q-81)."""


@final
class RouteOptions:
    __slots__ = ("_checker", "_context")

    def __init__(self, context: ServiceContext, checker: CapabilityChecker) -> None:
        self._context = context
        self._checker = checker

    @property
    def vocabulary(self) -> CapabilityVocabulary:
        return self._checker.vocabulary

    async def for_thread(
        self, thread_id: ThreadId, connector_id: ConnectorId, actor: UserId
    ) -> RouteOptionListing:
        """The routes `actor`'s connector offers, as the Thread's default route. Empty
        before the connector's first report."""
        stored = await self._context.storage.reports.find(connector_id)
        if stored is not None and stored.user_id != actor.value:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No connector of yours has this ID.",
                details={"resource_kind": "connector", "connector_id": str(connector_id)},
            )
        loaded = await self._context.runner.load(thread_id)
        overrides = await self._checker.overrides_for(loaded.view.bindings.content_version)
        workspace_file_steps = tuple(
            step.key
            for step in (loaded.outline.steps if loaded.outline is not None else ())
            if step.asks_for_workspace_file
        )
        if stored is None:
            return RouteOptionListing(
                options=(),
                report_received_at=None,
                overrides_used=overrides.project_items,
                workspace_file_steps=workspace_file_steps,
            )
        report = stored.capability_report()
        requirements = _default_route_requirements(loaded)
        options: list[RouteOption] = []
        for route in offered_routes(report):
            checks = [
                (step_key, self._checker.check(route, report, overrides, required))
                for step_key, required in requirements
            ]
            capabilities = checks[0][1].capabilities
            options.append(
                RouteOption(
                    route=route,
                    capabilities=capabilities,
                    fits=tuple(TurnFit(step_key, check.evaluations) for step_key, check in checks),
                )
            )
        return RouteOptionListing(
            options=tuple(options),
            report_received_at=stored.received_at,
            overrides_used=overrides.project_items,
            workspace_file_steps=workspace_file_steps,
        )

    async def automatic_settings(
        self,
        thread_id: ThreadId,
        connector_id: ConnectorId,
        actor: UserId,
        settings: ThreadSettings,
    ) -> ThreadSettings | None:
        """The Thread's settings with `automatic_route` of the routes `actor`'s connector
        offers it; `None` when the host chooses."""
        only_defaults = bool(settings.reply_tools.dmw) and set(settings.reply_tools.dmw) <= set(
            self._context.policy.default_reply_tools
        )
        listing = await self.for_thread(thread_id, connector_id, actor)
        chosen = automatic_route(listing, only_default_reply_tools=only_defaults)
        if chosen is None:
            return None
        route, drops_tools = chosen
        reply_tools = settings.reply_tools.model_copy(update={"dmw": []}) if drops_tools else None
        return settings.model_copy(
            update={"route": route} | ({} if reply_tools is None else {"reply_tools": reply_tools})
        )


def automatic_route(
    listing: RouteOptionListing, *, only_default_reply_tools: bool
) -> tuple[TurnRoute, bool] | None:
    """The route a Thread goes live on when its host chose none (F55): the connector's only
    ready route that runs every turn, as an agent with its own default model or an API
    route that lists one model; and whether the default memory tools come off its reply
    turns. As the hosting form decides: when the reply tools are only the defaults, a route
    without tools still fits, and they come off (memory.md MEM-3). With several ready
    routes, or none, the host chooses."""
    models_per_api_route = Counter(
        option.route.route_id for option in listing.options if option.route.kind == "api_key"
    )

    def reply_tools_gap(fit: TurnFit, evaluation: RequirementEvaluation) -> bool:
        return fit.step_key is None and evaluation.capability == "tools"

    def fits(option: RouteOption) -> bool:
        return option.capabilities.available and not any(
            evaluation.blocks
            and not (only_default_reply_tools and reply_tools_gap(fit, evaluation))
            for fit in option.fits
            for evaluation in fit.evaluations
        )

    ready = [
        option
        for option in listing.options
        if fits(option)
        and (
            option.route.model_id is None
            if option.route.kind == "agent"
            else models_per_api_route[option.route.route_id] == 1
        )
    ]
    if len(ready) != 1:
        return None
    (option,) = ready
    drops_tools = only_default_reply_tools and any(
        reply_tools_gap(fit, evaluation) and not evaluation.met
        for fit in option.fits
        for evaluation in fit.evaluations
    )
    return option.route, drops_tools


def _default_route_requirements(
    loaded: LoadedThread,
) -> list[tuple[str | None, tuple[CapabilityRequirement, ...]]]:
    settings = loaded.view.settings
    requirements: list[tuple[str | None, tuple[CapabilityRequirement, ...]]] = [
        (None, reply_requirements(settings.reply_tools))
    ]
    if loaded.outline is not None:
        requirements.extend(
            (step.key, step.requirements)
            for step in loaded.outline.steps
            if step.requirements is not None and step.key not in settings.step_routes
        )
    return requirements
