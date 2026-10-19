"""The capability report a connector sends in `connector.hello` and `capabilities.changed`
(connector-protocol.md, Capability report; connector.md CN-4).

No paths, no keys, no workspace names beyond the profile's own name.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

from pydantic import Field, StringConstraints

from dmw.threads.connector_hub.protocol.values import (
    LocalName,
    ModelIdentifier,
    Problem,
    ProtocolModel,
    ShortText,
    Timestamp,
)


class AgentStatus(StrEnum):
    READY = "ready"
    NOT_INSTALLED = "not_installed"
    NOT_LOGGED_IN = "not_logged_in"
    FAILED = "failed"


class ApiRouteStatus(StrEnum):
    READY = "ready"
    FAILED = "failed"


class AgentProfileKind(StrEnum):
    """Whether the agent runs with a profile of its own (CN-3) or the user's normal one."""

    DEDICATED = "dedicated"
    USER = "user"


class ModelListSource(StrEnum):
    CONFIGURED = "configured"
    PROVIDER_LIST = "provider_list"


class AccessSetting(StrEnum):
    ALLOW = "allow"
    DENY = "deny"


class Platform(ProtocolModel):
    """Operating system and architecture, as Node names them (`win32`, `x64`)."""

    os: Annotated[str, StringConstraints(min_length=1, max_length=32)]
    arch: Annotated[str, StringConstraints(min_length=1, max_length=32)]


class OfferedModel(ProtocolModel):
    model_id: ModelIdentifier
    display_name: ShortText


class AgentInfo(ProtocolModel):
    """What the agent said about itself in ACP `initialize`."""

    name: ShortText
    title: ShortText | None
    version: ShortText | None


class AdapterInfo(ProtocolModel):
    """The ACP adapter package that runs the agent."""

    package: ShortText
    version: ShortText | None


class PromptCapabilities(ProtocolModel):
    image: bool
    audio: bool
    embedded_context: bool


class McpTransports(ProtocolModel):
    http: bool
    sse: bool
    stdio: bool


class AgentReport(ProtocolModel):
    """One configured agent. Facts the connector could not observe are `null`."""

    agent_id: LocalName
    status: AgentStatus
    problem: Problem | None
    agent_info: AgentInfo | None
    adapter: AdapterInfo | None
    acp_protocol_version: Annotated[int, Field(ge=1)] | None
    prompt_capabilities: PromptCapabilities | None
    mcp_transports: McpTransports | None
    models: list[OfferedModel]
    models_observed_at: Timestamp | None
    """When the model list was seen, in the most recent session; `null` before any."""
    profile_kind: AgentProfileKind


class ApiRouteReport(ProtocolModel):
    """One configured API-key route. Whether the key is present, never the key."""

    route_id: LocalName
    status: ApiRouteStatus
    problem: Problem | None
    base_url_host: Annotated[str, StringConstraints(min_length=1, max_length=253)]
    key_present: bool
    models: list[OfferedModel]
    models_source: ModelListSource
    models_observed_at: Timestamp | None


class ProfileReport(ProtocolModel):
    """A permission profile by name and access levels (connector.md CN-8)."""

    name: LocalName
    has_workspace: bool
    read: AccessSetting
    write: AccessSetting
    execute: AccessSetting
    fetch: AccessSetting
    skill_servers: list[LocalName]


class CapabilityReport(ProtocolModel):
    connector_version: ShortText
    platform: Platform
    agents: list[AgentReport]
    api_routes: list[ApiRouteReport]
    permission_profiles: list[ProfileReport]
    skill_servers: list[LocalName]
    maximum_concurrent_turns: Annotated[int, Field(ge=1)]
