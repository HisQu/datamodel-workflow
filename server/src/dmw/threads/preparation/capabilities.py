"""Which models can run a step: the capability manifest and matching (connector.md CN-4,
workflows.md W-10, Q-25, Q-45).

Observed facts come first (the agent is ready, offers the model, has the profile, takes
image prompts); then the manifest, whose first entry matching route kind, agent and
model ID says `yes`, `no` or `unknown` per capability; else `unknown`. A step can use a
model only if every capability it requires is `yes` (Q-45 option (a) until decided).
"""

from __future__ import annotations

import fnmatch
import tomllib
from dataclasses import dataclass
from enum import StrEnum
from importlib import resources
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.connector_hub.protocol.capabilities import AgentStatus, ApiRouteStatus
from dmw.threads.connector_hub.protocol.turns import AgentRoute, ApiKeyRoute

if TYPE_CHECKING:
    from dmw.content import RequiredCapabilities
    from dmw.threads.connector_hub.protocol.capabilities import CapabilityReport
    from dmw.threads.connector_hub.protocol.turns import TurnRoute

SHIPPED_MANIFEST_PACKAGE: Final = "dmw.kernel"
SHIPPED_MANIFEST_FILE_NAME: Final = "model-capabilities.toml"


class Capability(StrEnum):
    YES = "yes"
    NO = "no"
    UNKNOWN = "unknown"


class ManifestEntry(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    route_kind: Literal["agent", "api_key"]
    agent: Annotated[str, Field(min_length=1)]
    """Glob over the agent's own name, or the API's host name."""
    model: Annotated[str, Field(min_length=1)]
    """Glob over the model ID; `*` also matches the agent's default model."""
    text: Capability
    reasoning: Capability
    tools: Capability
    skills: Capability
    image_input: Capability
    context_tokens: Annotated[int, Field(ge=1)] | None = None


class CapabilityManifest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    models: tuple[ManifestEntry, ...]

    def entry_for(self, route_kind: str, agent: str, model_id: str | None) -> ManifestEntry | None:
        for entry in self.models:
            if entry.route_kind != route_kind or not fnmatch.fnmatchcase(agent, entry.agent):
                continue
            if model_id is None and entry.model != "*":
                continue
            if model_id is not None and not fnmatch.fnmatchcase(model_id, entry.model):
                continue
            return entry
        return None


def load_capability_manifest(configured_file: str) -> CapabilityManifest:
    """The configured manifest, or the shipped one when the setting is empty."""
    try:
        if configured_file:
            text = Path(configured_file).read_text(encoding="utf-8")
        else:
            text = (
                resources.files(SHIPPED_MANIFEST_PACKAGE)
                .joinpath(SHIPPED_MANIFEST_FILE_NAME)
                .read_text(encoding="utf-8")
            )
        return CapabilityManifest.model_validate(tomllib.loads(text))
    except (OSError, tomllib.TOMLDecodeError, ValidationError) as error:
        raise DmwError(
            ErrorCode.CONFIGURATION_INVALID,
            "The model capability manifest cannot be read or is invalid.",
            details={"setting": "threads.model_capability_manifest_file"},
            cause=error,
        ) from error


@dataclass(frozen=True, slots=True)
class RouteCapabilities:
    """What DMW knows about one route on one connector."""

    available: bool
    """The agent or API route is ready and offers the model."""
    unavailable_reason: str | None
    agent_name: str | None
    text: Capability
    reasoning: Capability
    tools: Capability
    skills: Capability
    image_input: Capability
    context_tokens: int | None


def route_capabilities(  # noqa: PLR0911 - each observed fact can rule a route out
    route: TurnRoute, report: CapabilityReport, manifest: CapabilityManifest
) -> RouteCapabilities:
    match route:
        case AgentRoute():
            agent = next((a for a in report.agents if a.agent_id == route.agent_id), None)
            if agent is None or agent.status is not AgentStatus.READY:
                return _unavailable("agent_unavailable")
            if (
                route.model_id is not None
                and agent.models
                and all(offered.model_id != route.model_id for offered in agent.models)
            ):
                return _unavailable("model_unavailable")
            name = agent.agent_info.name if agent.agent_info is not None else agent.agent_id
            entry = manifest.entry_for("agent", name, route.model_id)
            images_observed = (
                agent.prompt_capabilities.image if agent.prompt_capabilities is not None else None
            )
            return _known(name, entry, images_observed=images_observed)
        case ApiKeyRoute():
            api_route = next((r for r in report.api_routes if r.route_id == route.route_id), None)
            if api_route is None or api_route.status is not ApiRouteStatus.READY:
                return _unavailable("agent_unavailable")
            if not api_route.key_present:
                return _unavailable("agent_unavailable")
            if api_route.models and all(
                offered.model_id != route.model_id for offered in api_route.models
            ):
                return _unavailable("model_unavailable")
            entry = manifest.entry_for("api_key", api_route.base_url_host, route.model_id)
            return _known(api_route.base_url_host, entry, images_observed=None)


@dataclass(frozen=True, slots=True)
class CapabilityGap:
    """A capability a step requires that a route lacks (`no`) or may lack (`unknown`)."""

    capability: str
    known: Literal[Capability.NO, Capability.UNKNOWN]


def capability_gaps(
    required: RequiredCapabilities, capabilities: RouteCapabilities
) -> list[CapabilityGap]:
    """The required capabilities that are not `yes`; unknown stays unknown (Q-45)."""
    gaps = [
        CapabilityGap(name, known)
        for name, needed, known in (
            ("text", required.text, capabilities.text),
            ("reasoning", required.reasoning, capabilities.reasoning),
            ("tools", required.tools, capabilities.tools),
            ("skills", required.skills, capabilities.skills),
            ("image_input", required.image_input, capabilities.image_input),
        )
        if needed and known is not Capability.YES
    ]
    minimum = required.minimum_context_tokens
    if minimum is not None:
        if capabilities.context_tokens is None:
            gaps.append(CapabilityGap("minimum_context_tokens", Capability.UNKNOWN))
        elif capabilities.context_tokens < minimum:
            gaps.append(CapabilityGap("minimum_context_tokens", Capability.NO))
    return gaps


def missing_capabilities(
    required: RequiredCapabilities, capabilities: RouteCapabilities
) -> list[str]:
    """The required capabilities that are not `yes`, by name."""
    return [gap.capability for gap in capability_gaps(required, capabilities)]


def offered_routes(report: CapabilityReport) -> list[TurnRoute]:
    """Every route a report offers: each agent with its default model and each model it
    listed, and each API route with each model it listed."""
    routes: list[TurnRoute] = []
    for agent in report.agents:
        routes.append(AgentRoute(kind="agent", agent_id=agent.agent_id, model_id=None))
        routes.extend(
            AgentRoute(kind="agent", agent_id=agent.agent_id, model_id=model.model_id)
            for model in agent.models
        )
    for api_route in report.api_routes:
        routes.extend(
            ApiKeyRoute(kind="api_key", route_id=api_route.route_id, model_id=model.model_id)
            for model in api_route.models
        )
    return routes


def _unavailable(reason: str) -> RouteCapabilities:
    unknown = Capability.UNKNOWN
    return RouteCapabilities(
        available=False,
        unavailable_reason=reason,
        agent_name=None,
        text=unknown,
        reasoning=unknown,
        tools=unknown,
        skills=unknown,
        image_input=unknown,
        context_tokens=None,
    )


def _known(
    name: str, entry: ManifestEntry | None, *, images_observed: bool | None
) -> RouteCapabilities:
    unknown = Capability.UNKNOWN
    image_input = entry.image_input if entry is not None else unknown
    if images_observed is False:
        image_input = Capability.NO
    return RouteCapabilities(
        available=True,
        unavailable_reason=None,
        agent_name=name,
        text=entry.text if entry is not None else unknown,
        reasoning=entry.reasoning if entry is not None else unknown,
        tools=entry.tools if entry is not None else unknown,
        skills=entry.skills if entry is not None else unknown,
        image_input=image_input,
        context_tokens=entry.context_tokens if entry is not None else None,
    )
