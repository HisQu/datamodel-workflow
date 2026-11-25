"""Which routes of a connector can run a Thread's turns, before it goes live (Q-63;
capabilities.md CAP-3).

The same check as preparation (T-4): each route the connector's latest report offers is
resolved from its facts and the overrides of the Thread's bound content, then matched with
what each turn the Thread's default route would run requires: `reply` turns, and every
agent step of its Workflow without a route of its own. Asked for one agent step, the
options are matched with that step's requirements alone: its own route's choices (F106).
Before a Thread exists, a start asks the same of the Workflow it would start (`for_start`), so
its LLMs are chosen before the first agent step can run (TR-A2-04).

This is the one place that decides whether a route fits (F106, Sol round 3 R3): when the
Thread's reply tools are only the defaults (`ThreadsPolicy.default_reply_tools`), a route
without tools still runs the replies, without those tools (memory.md MEM-3), and its fits say
so; and a Thread with no agent step left to run needs no route at all (`needs_route`): its tool
and person steps run without an LLM. The web app and automatic hosting read these answers.
Every capability keeps its source, so the web app can show where each fact came from. A
gap is a requirement not met: one known to fall short blocks the route, an unknown one is
shown as a warning (D17).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.capabilities.reasoning_levels import standard_reasoning_effort
from dmw.threads.capabilities.resolution import offered_routes
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.ports import NO_PREFERRED_LEVELS
from dmw.threads.preparation.turn_policy import (
    effective_dmw_tools,
    reply_requirements,
    with_saving_requirement,
)
from dmw.threads.protocol.capabilities import ItemToolsWorkspace
from dmw.threads.protocol.turns import AgentRoute
from dmw.threads.services.turns.sessions import stored_report

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.content.public.process import CapabilityRequirement
    from dmw.kernel.capability_vocabulary import CapabilityVocabulary
    from dmw.kernel.ids import ConnectorId, ThreadId, UserId
    from dmw.kernel.refs import VersionRef
    from dmw.threads.capabilities.matching import RequirementEvaluation
    from dmw.threads.capabilities.resolution import RouteCapabilities
    from dmw.threads.capabilities.route_check import CapabilityChecker
    from dmw.threads.domain.path_types import PathView, WorkflowOutline
    from dmw.threads.domain.settings import ThreadSettings
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import MemoryPermissions, ReasoningLevelPreferences
    from dmw.threads.protocol.capabilities import ProfileReport
    from dmw.threads.protocol.turns import TurnRoute
    from dmw.threads.services.dependencies import ServiceContext


_FINISHED: Final = frozenset({StepProgressState.DONE, StepProgressState.SKIPPED})
"""An agent step in these states runs no more turns, so needs no route."""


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
    """Each turn's fit as it would run on this route: with the default reply tools taken off
    where they come off (`drops_default_reply_tools`)."""
    drops_default_reply_tools: bool = False
    """The route has no tools and the reply tools are only the defaults: they come off it."""
    standard_reasoning_effort: str | None = None
    """An agent route's level for "Standard": the person's or the installation's preferred
    level, where the agent offers it (`standard_reasoning_effort`); `None`: the agent's own."""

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
    permission_profiles: tuple[ProfileReport, ...] = ()
    """The permission profiles the connector offers, as its latest report has them."""
    suggested_permission_profile: str = ""
    """The profile to run the Thread with on this connector (`suggested_profile`)."""
    needs_route: bool = True
    """An agent step is left to run (or, for a start, the Workflow has one): without one the
    Thread goes live and runs its tool and person steps with no route."""


@final
class RouteOptions:
    __slots__ = ("_checker", "_context", "_memory_permissions", "_reasoning_levels")

    def __init__(
        self,
        context: ServiceContext,
        checker: CapabilityChecker,
        memory_permissions: MemoryPermissions | None,
        reasoning_levels: ReasoningLevelPreferences | None = None,
    ) -> None:
        self._context = context
        self._checker = checker
        self._memory_permissions = memory_permissions
        self._reasoning_levels = reasoning_levels

    @property
    def vocabulary(self) -> CapabilityVocabulary:
        return self._checker.vocabulary

    async def for_thread(
        self,
        thread_id: ThreadId,
        connector_id: ConnectorId,
        actor: UserId,
        *,
        step_key: str | None = None,
    ) -> RouteOptionListing:
        """The routes `actor`'s connector offers, as the Thread's default route, or as
        `step_key`'s own route when given. Empty before the connector's first report."""
        loaded = await self._context.runner.load(thread_id)
        progress = loaded.view.step_progress
        return await self._listing(
            connector_id,
            actor,
            outline=loaded.outline,
            content_version=loaded.view.bindings.content_version,
            settings=loaded.view.settings,
            step_key=step_key,
            agent_steps=frozenset(
                step.key
                for step in (loaded.outline.steps if loaded.outline is not None else ())
                if step.requirements is not None
                and (step.key not in progress or progress[step.key].state not in _FINISHED)
            ),
        )

    async def for_start(  # noqa: PLR0913 - one start's facts, by keyword
        self,
        *,
        workflow: VersionRef,
        content_version: str,
        settings: ThreadSettings,
        connector_id: ConnectorId | None,
        actor: UserId,
        step_key: str | None = None,
    ) -> RouteOptionListing:
        """The same before a Thread exists: the routes of `actor`'s connector for a start of
        `workflow` at `content_version` with `settings`, whose `step_routes` say which steps
        have a route of their own. With no connector: no routes, only whether the start needs
        one (`needs_route`), which the start form asks before any PC is chosen."""
        outline = await self._context.outlines.outline(str(workflow), content_version)
        return await self._listing(
            connector_id,
            actor,
            outline=outline,
            content_version=content_version,
            settings=settings,
            step_key=step_key,
            agent_steps=frozenset(
                step.key
                for step in (outline.steps if outline is not None else ())
                if step.requirements is not None
            ),
        )

    async def _listing(  # noqa: PLR0913 - what a listing is matched with, by keyword
        self,
        connector_id: ConnectorId | None,
        actor: UserId,
        *,
        outline: WorkflowOutline | None,
        content_version: str,
        settings: ThreadSettings,
        step_key: str | None,
        agent_steps: frozenset[str],
    ) -> RouteOptionListing:
        """`agent_steps`: the agent steps left to run; none: no route is needed."""
        stored = (
            None if connector_id is None else await self._context.storage.reports.find(connector_id)
        )
        if stored is not None and stored.user_id != actor.value:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No connector of yours has this ID.",
                details={"resource_kind": "connector", "connector_id": str(connector_id)},
            )
        overrides = await self._checker.overrides_for(content_version)
        workspace_file_steps = tuple(
            step.key
            for step in (outline.steps if outline is not None else ())
            if step.asks_for_workspace_file
        )
        current_profile = settings.permission_profile
        if stored is None:
            return RouteOptionListing(
                options=(),
                report_received_at=None,
                overrides_used=overrides.project_items,
                workspace_file_steps=workspace_file_steps,
                suggested_permission_profile=current_profile,
                needs_route=bool(agent_steps),
            )
        report = stored.capability_report()
        profiles = tuple(report.permission_profiles)
        personal_policy = (
            await self._memory_permissions.personal_policy(actor)
            if self._memory_permissions is not None
            else "off"
        )
        tools = effective_dmw_tools(settings.reply_tools.dmw, personal_policy)
        settings = settings.model_copy(
            update={"reply_tools": settings.reply_tools.model_copy(update={"dmw": tools})}
        )
        requirements = (
            _default_route_requirements(outline, settings)
            if step_key is None
            else _step_route_requirements(outline, step_key)
        )
        requirements = [
            (turn, with_saving_requirement(required, tools)) for turn, required in requirements
        ]
        only_default_tools = bool(tools) and set(tools) <= set(
            self._context.policy.default_reply_tools
        )
        without_tools = reply_requirements(())
        routes = offered_routes(report)
        # The route chosen already is answered too, offered or not: the web app reads its
        # availability here and never decides it from the report (CP-11).
        chosen = settings.route_for(step_key)
        if isinstance(chosen, AgentRoute):
            chosen = chosen.model_copy(update={"reasoning_effort": None})
        if chosen is not None and chosen not in routes:
            routes.append(chosen)
        preferred = (
            await self._reasoning_levels.preferred_levels(actor)
            if self._reasoning_levels is not None
            else NO_PREFERRED_LEVELS
        )
        options: list[RouteOption] = []
        for route in routes:
            checks = [
                (turn, self._checker.check(route, report, overrides, required))
                for turn, required in requirements
            ]
            # The default reply tools come off a route without tools: replies are matched
            # without them there, and the option says they come off.
            drops = only_default_tools and any(
                turn is None and evaluation.capability == "tools" and not evaluation.met
                for turn, check in checks
                for evaluation in check.evaluations
            )
            if drops:
                checks = [
                    (turn, self._checker.check(route, report, overrides, without_tools))
                    if turn is None
                    else (turn, check)
                    for turn, check in checks
                ]
            options.append(
                RouteOption(
                    route=route,
                    capabilities=checks[0][1].capabilities,
                    fits=tuple(TurnFit(turn, check.evaluations) for turn, check in checks),
                    drops_default_reply_tools=drops,
                    standard_reasoning_effort=(
                        standard_reasoning_effort(route, report, preferred)
                        if isinstance(route, AgentRoute)
                        else None
                    ),
                )
            )
        return RouteOptionListing(
            options=tuple(options),
            report_received_at=stored.received_at,
            overrides_used=overrides.project_items,
            workspace_file_steps=workspace_file_steps,
            permission_profiles=profiles,
            suggested_permission_profile=suggested_profile(
                profiles, current_profile, workspace_file_steps
            ),
            needs_route=bool(agent_steps),
        )


def suggested_profile(
    profiles: Sequence[ProfileReport], current: str, workspace_file_steps: Sequence[str]
) -> str:
    """The permission profile to run with (Q-81): `current` if the connector offers it,
    unless a step asks for a workspace file and it doesn't open the workspace to tools; then
    the first profile that does. Without any, `current` or the first offered."""
    own = next((profile for profile in profiles if profile.name == current), None)
    if workspace_file_steps and not _opens_workspace_to_tools(own):
        opening = next(
            (profile for profile in profiles if _opens_workspace_to_tools(profile)), None
        )
        if opening is not None:
            return opening.name
    if own is not None:
        return own.name
    return profiles[0].name if profiles else current


def _opens_workspace_to_tools(profile: ProfileReport | None) -> bool:
    return profile is not None and profile.item_tools_workspace is not ItemToolsWorkspace.NONE


async def require_workspace_open_to_tools(storage: ThreadsStorage, view: PathView) -> None:
    """A path in the host's workspace is taken only while the Run's permission profile, as the
    host's connector last reported it, opens the workspace to tools (Q-81): else the tool that
    reads it is refused later. With no PC or report, or a profile the PC doesn't list, the
    turn's own checks decide (`ensure_capable`, the connector's admission)."""
    stored = await stored_report(storage, view)
    if stored is None:
        return
    name = view.settings.permission_profile
    profile = next((p for p in stored.report.permission_profiles if p.name == name), None)
    if profile is None or _opens_workspace_to_tools(profile):
        return
    raise DmwError(
        ErrorCode.CAPABILITY_MISMATCH,
        "The Run's file access on its PC does not open the workspace to tools, so the file "
        "can't be read. Choose a file access that opens it, then send the path again.",
        details={
            "missing": ["item_tools_workspace"],
            "permission_profile": name,
            "connector_id": view.attached_connector,
        },
    )


def _step_route_requirements(
    outline: WorkflowOutline | None, step_key: str
) -> list[tuple[str | None, tuple[CapabilityRequirement, ...]]]:
    step = next(
        (
            found
            for found in (outline.steps if outline is not None else ())
            if found.key == step_key and found.requirements is not None
        ),
        None,
    )
    if step is None or step.requirements is None:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "The Workflow has no agent step with this key.",
            details={"resource_kind": "step", "step_key": step_key},
        )
    return [(step.key, step.requirements)]


def _default_route_requirements(
    outline: WorkflowOutline | None, settings: ThreadSettings
) -> list[tuple[str | None, tuple[CapabilityRequirement, ...]]]:
    requirements: list[tuple[str | None, tuple[CapabilityRequirement, ...]]] = [
        (None, reply_requirements(settings.reply_tools.dmw))
    ]
    if outline is not None:
        requirements.extend(
            (step.key, step.requirements)
            for step in outline.steps
            if step.requirements is not None and step.key not in settings.step_routes
        )
    return requirements
