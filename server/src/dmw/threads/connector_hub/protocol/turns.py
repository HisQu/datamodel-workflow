"""What a turn is on the wire: `TurnStart` out, progress events and `TurnFinished` back
(connector-protocol.md, Messages; threads.md T-4, T-5, T-12)."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self

from pydantic import ConfigDict, Field, StringConstraints, model_validator

from dmw.threads.connector_hub.protocol.values import (
    GtaComponent,
    LocalName,
    ModelIdentifier,
    Problem,
    ProtocolModel,
    Sha256Digest,
    ShortText,
    Timestamp,
    UuidV7,
)

if TYPE_CHECKING:
    from pydantic.config import JsonDict

TurnAttempt = Annotated[int, Field(ge=1)]
"""Grows only when a turn is re-sent after a retriable rejection."""

DmwToolName = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,62}$")]

ToolCallIdentifier = Annotated[str, StringConstraints(min_length=1, max_length=200)]
"""The agent's ID of one of its tool calls."""

StepKey = Annotated[
    str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,62}(\.[a-z][a-z0-9_]{0,62}){0,7}$")
]
"""A step's key in the flattened Workflow: `<outer key>.<inner key>` inside sub-workflows
(processes.md P-13)."""


class TurnKind(StrEnum):
    REPLY = "reply"
    STEP = "step"


class AgentSessionMode(StrEnum):
    CONTINUE = "continue"
    FRESH = "fresh"
    ISOLATED = "isolated"


class InputPurpose(StrEnum):
    """Why a block is in the frozen input (threads.md T-4)."""

    AGENT_INSTRUCTIONS = "agent_instructions"
    HISTORY_PREAMBLE = "history_preamble"
    PENDING_MESSAGES = "pending_messages"
    STEP_PROMPT = "step_prompt"
    TURN_NOTE = "turn_note"


class AgentRoute(ProtocolModel):
    """Run through an agent the user is logged into (ACP)."""

    kind: Literal["agent"]
    agent_id: LocalName
    model_id: ModelIdentifier | None
    """`null` keeps the agent's default model."""


class ApiKeyRoute(ProtocolModel):
    """Run through an OpenAI-compatible API with a key kept on the PC."""

    kind: Literal["api_key"]
    route_id: LocalName
    model_id: ModelIdentifier


TurnRoute = Annotated[AgentRoute | ApiKeyRoute, Field(discriminator="kind")]


class AgentSessionRequest(ProtocolModel):
    mode: AgentSessionMode
    key: UuidV7


class InputBlock(ProtocolModel):
    purpose: InputPurpose
    text: str


class TurnTools(ProtocolModel):
    dmw: list[DmwToolName]
    skill_servers: list[LocalName]
    agent_skills: list[LocalName]


class TurnLimits(ProtocolModel):
    timeout_seconds: Annotated[int, Field(ge=1)]
    maximum_tool_rounds: Annotated[int, Field(ge=1)]


class McpAccess(ProtocolModel):
    """The MCP endpoint and the token scoped to this agent session; the only secret the
    server ever sends."""

    url: Annotated[str, StringConstraints(pattern=r"^https?://\S+$")]
    token: Annotated[str, StringConstraints(pattern=r"^dmwm_[A-Za-z0-9_-]+$")]
    expires_at: Timestamp


class TurnStart(ProtocolModel):
    turn_id: UuidV7
    attempt: TurnAttempt
    thread_id: UuidV7
    project_id: UuidV7
    request_entry_number: Annotated[int, Field(ge=1)]
    """The `turn_requested` entry this turn is."""
    based_on_entry_number: Annotated[int, Field(ge=1)]
    """The last entry its input reflects."""
    kind: TurnKind
    step_key: StepKey | None
    route: TurnRoute
    permission_profile: LocalName
    agent_session: AgentSessionRequest
    input: list[InputBlock]
    input_digest: Sha256Digest
    """`sha256:` of the canonical JSON of `input`; the connector checks it before use."""
    tools: TurnTools
    limits: TurnLimits
    mcp: McpAccess | None
    """Present for `fresh` and `isolated` sessions."""


# ---------------------------------------------------------------- progress


class ToolKind(StrEnum):
    """ACP's tool kinds."""

    READ = "read"
    EDIT = "edit"
    DELETE = "delete"
    MOVE = "move"
    SEARCH = "search"
    EXECUTE = "execute"
    THINK = "think"
    FETCH = "fetch"
    SWITCH_MODE = "switch_mode"
    OTHER = "other"


class ToolCallStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class PlanEntryPriority(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class PlanEntryStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class MessageDeltaEvent(ProtocolModel):
    kind: Literal["message_delta"]
    message_index: Annotated[int, Field(ge=0)]
    text: str


class ToolCallEvent(ProtocolModel):
    kind: Literal["tool_call"]
    tool_call_id: ToolCallIdentifier
    title: str
    tool_kind: ToolKind
    status: ToolCallStatus


class PlanEntry(ProtocolModel):
    content: str
    priority: PlanEntryPriority
    status: PlanEntryStatus


class PlanEvent(ProtocolModel):
    kind: Literal["plan"]
    entries: list[PlanEntry]


ProgressEvent = Annotated[
    MessageDeltaEvent | ToolCallEvent | PlanEvent, Field(discriminator="kind")
]


# ---------------------------------------------------------------- result


class TurnOutcome(StrEnum):
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StopReason(StrEnum):
    END_TURN = "end_turn"
    MAX_TOKENS = "max_tokens"
    MAX_TURN_REQUESTS = "max_turn_requests"
    REFUSAL = "refusal"
    CANCELLED = "cancelled"


class SessionUse(StrEnum):
    CONTINUED = "continued"
    FRESH = "fresh"
    ISOLATED = "isolated"


class ProviderContact(StrEnum):
    """Whether a provider may have been reached, and so may have charged (T-11)."""

    NONE = "none"
    POSSIBLE = "possible"
    CONFIRMED = "confirmed"


class RouteKind(StrEnum):
    AGENT = "agent"
    API_KEY = "api_key"


class UsageSource(StrEnum):
    PROVIDER_REPORTED = "provider_reported"
    AGENT_REPORTED = "agent_reported"


class LocalToolCall(ProtocolModel):
    """A tool call the agent made on the PC. `locations` are workspace-relative; anything
    outside is `<outside workspace>`. No content."""

    tool_call_id: ToolCallIdentifier
    title: str
    tool_kind: ToolKind
    status: ToolCallStatus
    locations: list[str]


TokenCount = Annotated[int, Field(ge=0)]


class UsageCost(ProtocolModel):
    amount: Annotated[float, Field(ge=0)]
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]


class PayerKind(StrEnum):
    """Whose key-use grant paid for a turn on a server key (ADR-0023)."""

    OWN = "own"
    """The user who caused the turn."""
    HOST = "host"
    """The Thread's host, for another participant's turn, where the key allows it."""
    POOL = "pool"
    """The installation's global pool."""


class UsagePayer(ProtocolModel):
    kind: PayerKind
    user_id: UuidV7 | None
    """The user whose grant paid; `null` for the pool."""
    grant_id: UuidV7


class UsageRecord(ProtocolModel):
    """One provider exchange. Unknown values are `null`, never `0` (threads.md T-12)."""

    route_kind: RouteKind
    agent_name: ShortText | None
    agent_version: ShortText | None
    provider: ShortText | None
    model_id: ModelIdentifier | None
    input_tokens: TokenCount | None
    output_tokens: TokenCount | None
    cached_input_tokens: TokenCount | None
    reasoning_tokens: TokenCount | None
    cost: UsageCost | None
    source: UsageSource
    cache_write_input_tokens: TokenCount | None = None
    """Input tokens written to the provider's prompt cache; optional, added after the first
    connectors."""
    payer: UsagePayer | None = Field(default=None, exclude_if=lambda payer: payer is None)
    """Server keys: whose grant paid. Absent on a connector, where the PC's owner pays."""


class UsageTotals(ProtocolModel):
    input_tokens: TokenCount | None
    output_tokens: TokenCount | None
    cached_input_tokens: TokenCount | None
    reasoning_tokens: TokenCount | None
    cost: UsageCost | None
    cache_write_input_tokens: TokenCount | None = None


class TurnUsage(ProtocolModel):
    records: list[UsageRecord]
    total: UsageTotals


class AgentRan(ProtocolModel):
    """What actually ran."""

    name: ShortText
    version: ShortText | None
    model_id: ModelIdentifier | None
    gta: GtaComponent | None = None
    """API-key turns: the GTA that called the provider (ADR-0020)."""


_PROBLEM_REQUIRED_WHEN_FAILED: Final[JsonDict] = {
    "if": {"properties": {"outcome": {"const": "failed"}}, "required": ["outcome"]},
    "then": {"properties": {"problem": {"type": "object"}}},
}
"""The schema form of `TurnFinished`'s rule that a failed turn names its problem."""


class TurnFinished(ProtocolModel):
    model_config = ConfigDict(json_schema_extra=_PROBLEM_REQUIRED_WHEN_FAILED)

    turn_id: UuidV7
    attempt: TurnAttempt
    outcome: TurnOutcome
    stop_reason: StopReason | None
    agent_messages: list[str]
    """Every agent message of the turn, in order; the last is the answer."""
    local_tool_calls: list[LocalToolCall]
    usage: TurnUsage
    agent: AgentRan
    session_use: SessionUse
    agent_compacted_context: bool
    provider_contact: ProviderContact
    problem: Problem | None
    """Required when `outcome` is `failed`."""
    started_at: Timestamp
    finished_at: Timestamp

    @model_validator(mode="after")
    def _failed_turn_names_its_problem(self) -> Self:
        if self.outcome is TurnOutcome.FAILED and self.problem is None:
            message = "a failed turn must carry its problem"
            raise ValueError(message)
        return self
