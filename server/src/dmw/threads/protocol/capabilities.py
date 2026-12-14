"""The capability report a connector sends in `connector.hello` and `capabilities.changed`
(connector-protocol.md, Capability report; connector.md CN-4; capabilities.md CAP-1, CAP-2).

No paths, no keys, no workspace names beyond the profile's own name. Capability facts are
what the connector discovered, probed, observed or its owner asserted, each with its source
and time; the server resolves them (CAP-3).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Final, Literal

from pydantic import Field, StrictBool, StrictInt, StringConstraints, model_validator

from dmw.threads.protocol.turns import AgentSetupKind, PermissionModeKind
from dmw.threads.protocol.values import (
    GtaComponent,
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


class AgentRuntime(StrEnum):
    """How the connector runs the agent (ADR-0019's agent-runtime port)."""

    ACP = "acp"


class ApiKind(StrEnum):
    """The provider of an API-key route; GTA calls its newest native API (ADR-0020)."""

    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"
    OPENAI_COMPATIBLE = "openai_compatible"
    """An OpenAI-compatible server such as KISSKI, through chat completions."""


class ProviderRouteState(StrEnum):
    """What GTA last saw of a route's key and account (`routes.status`, ADR-0020)."""

    OK = "ok"
    INVALID_KEY = "invalid_key"
    INSUFFICIENT_CREDITS = "insufficient_credits"
    RATE_LIMITED = "rate_limited"
    UNAVAILABLE = "unavailable"

    @property
    def blocks_turns(self) -> bool:
        """A refused key or exhausted credit fails every turn; route matching skips the
        route (Q-93). A rate limit or an outage passes."""
        return self in {ProviderRouteState.INVALID_KEY, ProviderRouteState.INSUFFICIENT_CREDITS}


class RouteKind(StrEnum):
    AGENT = "agent"
    API_KEY = "api_key"


class FactSource(StrEnum):
    """Where a fact the connector reports comes from (capabilities.md CAP-1). The server
    adds the project's and the installation's overrides."""

    REPORTED = "reported"
    """The agent's ACP `initialize` or session, or the provider's model listing."""
    PROBED = "probed"
    """An explicit test the user started."""
    OBSERVED = "observed"
    """Finished turns on this connector."""
    OVERRIDE_HOST = "override_host"
    """The PC owner's assertion in `connector.toml`."""


class FactProvenance(StrEnum):
    """Whether a fact's value is what its source states, or only an estimate it passed on."""

    STATED = "stated"
    """What the agent, provider, probe or owner states: it decides (CAP-3)."""
    ESTIMATE = "estimate"
    """A value the source does not mark as the provider's own, such as an ACP
    `usage_update.size` no adapter marks: a hint that is shown and never decides (D17)."""


class AgentProfileKind(StrEnum):
    """Whether the agent runs with a profile of its own (CN-3) or the user's normal one."""

    DEDICATED = "dedicated"
    USER = "user"


class ProviderRouteStatus(ProtocolModel):
    state: ProviderRouteState
    observed_at: Timestamp
    retry_after_seconds: Annotated[float, Field(ge=0)] | None
    """The provider's wait, for `rate_limited` and some `insufficient_credits`."""


class ModelListSource(StrEnum):
    CONFIGURED = "configured"
    PROVIDER_LIST = "provider_list"


class AccessSetting(StrEnum):
    ALLOW = "allow"
    DENY = "deny"


class ExecuteSetting(StrEnum):
    """Running programs (threads.md T-3c): `sandboxed` allows them only where the agent's own
    OS sandbox confines them to the Run's box."""

    ALLOW = "allow"
    DENY = "deny"
    SANDBOXED = "sandboxed"


class ItemToolsWorkspace(StrEnum):
    """Whether reviewed item tools may use a profile's workspace (Q-81)."""

    NONE = "none"
    READ = "read"
    READ_WRITE = "read_write"


class Platform(ProtocolModel):
    """Operating system and architecture, as Node names them (`win32`, `x64`)."""

    os: Annotated[str, StringConstraints(min_length=1, max_length=32)]
    arch: Annotated[str, StringConstraints(min_length=1, max_length=32)]


class OfferedModel(ProtocolModel):
    model_id: ModelIdentifier
    display_name: ShortText


class OfferedEffort(ProtocolModel):
    """A reasoning effort an agent offers: a value of its ACP `thought_level` option."""

    effort_id: ModelIdentifier
    display_name: ShortText


class OfferedPermissionMode(ProtocolModel):
    """A permission mode an agent offers, by its kind, in the agent's own words (TA-3)."""

    kind: PermissionModeKind
    display_name: ShortText | None
    """The agent's own name; `null` for an agent DMW carries no adapter for, whose own mode is
    its Auto."""
    description: ShortText | None
    """The agent's own description; for `full_access`, the warning the agent shows."""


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


class ModelCatalogueState(StrEnum):
    READ = "read"
    FAILED = "failed"
    """The command failed, ran past its time or printed more than allowed."""


class ModelCatalogueFailureCause(StrEnum):
    """Why a catalogue was not read, in safe words only: never its output, stderr or a path."""

    NOT_STARTED = "not_started"
    """Its program did not start."""
    TIMED_OUT = "timed_out"
    """Its program did not answer in time."""
    NO_CATALOGUE = "no_catalogue"
    """Its program ended without printing a catalogue: it failed, or printed something else."""


class ModelCatalogueReport(ProtocolModel):
    """What came of an agent's model catalogue, in counts only: never a row, an argument or
    a path (capabilities.md, R2-4)."""

    state: ModelCatalogueState
    read_at: Timestamp | None
    facts_reported: Annotated[int, Field(ge=0)]
    facts_invalid: Annotated[int, Field(ge=0)]
    """Rows the protocol would refuse, such as a model ID over 200 characters: left out."""
    facts_over_budget: Annotated[int, Field(ge=0)]
    """Valid rows left out because the report's fact limit was reached."""
    cause: ModelCatalogueFailureCause | None = None
    """Why a `failed` read failed; `null` for a read one, or from connectors that predate it."""


class AgentProgramReport(ProtocolModel):
    """Which program an agent runs, and the one the connector's release pins and was tested
    with (ADR-0046 D-5, S-10). Versions are release versions only; never a path."""

    choice: Literal["bundled", "own"]
    """`bundled`: the tested program the release pins; `own`: the person's own install."""
    version: ShortText | None
    """The version that runs; `null` when it printed none the connector could read."""
    tested_version: ShortText | None
    """The tested program's version; `null` where DMW bundles none for that system."""
    tested_present: bool
    """Whether the tested program is on that PC."""


class AccountChangeFailure(StrEnum):
    """Why the agent's last sign-in or sign-out on that PC failed (IM-CONNECTORS), so the web
    app can say it in its own words; never the agent's text. A cancelled one is not reported."""

    SIGN_OUT_UNSUPPORTED = "sign_out_unsupported"
    """The agent offers no sign-out of its own; it is still signed in."""
    SIGN_OUT_FAILED = "sign_out_failed"
    """Its sign-out failed or did not end in time; it is still signed in."""
    SIGN_IN_UNSUPPORTED = "sign_in_unsupported"
    """It offers no sign-in the connector can start."""
    SIGN_IN_TIMED_OUT = "sign_in_timed_out"
    """Its sign-in was not finished in the browser in time."""
    SIGN_IN_FAILED = "sign_in_failed"
    """Its sign-in failed, or the agent did not start."""


class AgentStatusBySetup(ProtocolModel):
    """The status a turn with each setup meets (agent-profiles.md AP-1): an agent on the
    person's profile has a login of its own for each (connector.md TA-5b)."""

    extend: AgentStatus
    dmw_only: AgentStatus


class AgentReport(ProtocolModel):
    """One configured agent. Facts the connector could not observe are `null`."""

    agent_id: LocalName
    status: AgentStatus
    """The status of the agent's default setup, the one the Connectors page shows."""
    status_by_setup: AgentStatusBySetup | None = None
    """`null` from connectors that predate it (0.1.15 and older): `status` then holds for
    every setup."""
    problem: Problem | None
    agent_info: AgentInfo | None
    adapter: AdapterInfo | None
    acp_protocol_version: Annotated[int, Field(ge=1)] | None
    prompt_capabilities: PromptCapabilities | None
    mcp_transports: McpTransports | None
    models: list[OfferedModel]
    models_observed_at: Timestamp | None
    """When the model list was seen, in the most recent session; `null` before any."""
    default_model_id: ModelIdentifier | None = None
    """The model a new session starts with, as the most recent session showed it (F106);
    `null` before any, or from connectors that predate it."""
    reasoning_efforts: list[OfferedEffort] = Field(default_factory=list)
    """The reasoning efforts the agent offers for its default model, from the same session;
    empty when it offers none, or from connectors that predate it."""
    profile_kind: AgentProfileKind
    runtime: AgentRuntime = AgentRuntime.ACP
    model_catalogue: ModelCatalogueReport | None = None
    """`null`: the agent has no catalogue, or the connector predates it."""
    omitted_facts: Annotated[int, Field(ge=0)] = 0
    """This route's optional facts (observations, reports) left out at the report's shared
    limit: a diagnostic that never blocks (R4-2). `0` from connectors that predate it."""
    program: AgentProgramReport | None = None
    """The agent's program; `null` for an agent without a known program, or from connectors
    that predate it."""
    permission_modes: list[OfferedPermissionMode] | None = None
    """The kinds of permission mode the agent offers, from its latest session; empty before
    one, or for an agent whose modes DMW can't tell apart. `null` from connectors before
    `run_permission_modes/1`, which run the PC owner's own mode."""
    account_change_failed: AccountChangeFailure | None = None
    """Why its last sign-in or sign-out there failed; `null` once the next one starts, when
    none failed, or from connectors that predate it."""

    def status_for(self, setup: AgentSetupKind) -> AgentStatus:
        """The status a turn with `setup` meets."""
        by_setup = self.status_by_setup
        if by_setup is None:
            return self.status
        return by_setup.extend if setup is AgentSetupKind.EXTEND else by_setup.dmw_only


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
    api: ApiKind | None = None
    """`null` from connectors that predate it."""
    provider_status: ProviderRouteStatus | None = None
    """`null` until a call, discovery or probe has shown the route's state."""
    omitted_facts: Annotated[int, Field(ge=0)] = 0
    """This route's optional facts left out at the report's shared limit (R4-2)."""


MAXIMUM_REPORTED_FACTS: Final = 20000

CapabilityKeyName = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,63}$")]
"""A key of the open capability vocabulary (CAP-5), such as `tools` or `context_tokens`."""

type FactValue = StrictBool | StrictInt | ShortText


class FactSubject(ProtocolModel):
    """What a fact is about: one configured route and, optionally, one model of it."""

    route_kind: RouteKind
    route_id: LocalName
    model_id: ModelIdentifier | None
    """`null`: the route as a whole, so every model of it and the agent's default model."""


class CapabilityFact(ProtocolModel):
    subject: FactSubject
    key: CapabilityKeyName
    value: FactValue
    source: FactSource
    observed_at: Timestamp
    evidence: ShortText
    """Which response field, probe or turn said so, such as
    `anthropic_models: capabilities.image_input.supported`. Never a key or a path."""
    provenance: FactProvenance = FactProvenance.STATED
    """Connectors that predate it send none: `stated`, except an agent route's observed
    context window (`legacy_provenance`)."""

    @model_validator(mode="before")
    @classmethod
    def legacy_provenance(cls, data: object) -> object:
        """A fact without `provenance` comes from a connector that predates it (R3-1). Such
        a connector sent each ACP `usage_update.size` as an agent route's `observed`
        `context_tokens`, which no adapter marks as the provider's: that one is an estimate.
        An API-key route's observed window was GTA's, from the provider's own overflow
        error, and stays stated (R4-1). Decided from the fact's structure alone (route
        kind, source, key), for incoming and stored reports alike."""
        if not isinstance(data, dict) or "provenance" in data:
            return data
        subject = data.get("subject")
        route_kind = subject.get("route_kind") if isinstance(subject, dict) else None
        if (
            route_kind == RouteKind.AGENT.value
            and data.get("source") == FactSource.OBSERVED.value
            and data.get("key") == "context_tokens"
        ):
            return {**data, "provenance": FactProvenance.ESTIMATE.value}
        return data


class ProfileReport(ProtocolModel):
    """A permission profile by name and access levels (connector.md CN-8)."""

    name: LocalName
    has_workspace: bool
    read: AccessSetting
    write: AccessSetting
    execute: ExecuteSetting
    fetch: AccessSetting
    skill_servers: list[LocalName]
    item_tools_workspace: ItemToolsWorkspace = ItemToolsWorkspace.NONE
    """`none` from connectors that predate it."""


class ApprovalPageReport(ProtocolModel):
    """Where the PC owner approves tool versions on this PC (connector.md TA-1, TA-4): the
    connector's own page on the loopback address. Never a token; the web app only links
    to it."""

    url: Annotated[str, StringConstraints(pattern=r"^http://127\.0\.0\.1:[1-9][0-9]{0,4}/$")]


class CapabilityReport(ProtocolModel):
    connector_version: ShortText
    platform: Platform
    agents: list[AgentReport]
    api_routes: list[ApiRouteReport]
    permission_profiles: list[ProfileReport]
    skill_servers: list[LocalName]
    maximum_concurrent_turns: Annotated[int, Field(ge=1)] | None
    """The PC owner's agents at once (connector.md CN-14), `null` for unlimited. Connectors before
    PK-2 report their turn limit."""
    facts: list[CapabilityFact] = Field(default_factory=list, max_length=MAXIMUM_REPORTED_FACTS)
    """Empty from connectors that predate capability facts."""
    gta: GtaComponent | None = None
    """The GTA sidecar of the API-key routes; `null` before it first started."""
    approval_page: ApprovalPageReport | None = None
    """The connector's local tool approval page; `null` when it serves none or predates it."""

    def api_route(self, route_id: str) -> ApiRouteReport | None:
        return next((route for route in self.api_routes if route.route_id == route_id), None)
