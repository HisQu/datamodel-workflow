"""What a turn is on the wire: `TurnStart` out and `TurnFinished` back; its progress events
are in `progress.py` (connector-protocol.md, Messages; threads.md T-4, T-5, T-12)."""

from __future__ import annotations

from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self

from pydantic import ConfigDict, Field, StringConstraints, model_validator

from dmw.kernel.json_forms import JcsDigest
from dmw.threads.protocol.draft_messages import StepDraft
from dmw.threads.protocol.progress import ToolCallIdentifier, ToolCallStatus, ToolKind
from dmw.threads.protocol.values import (
    GtaComponent,
    LocalName,
    ModelIdentifier,
    PermissionProfileName,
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
    RESUME = "resume"
    """A new session key that continues the agent's own conversation of an earlier,
    closed session (`resumes`), through the agent's ACP `session/resume` or `session/load`;
    closed after the turn like an isolated one (F105)."""

    @property
    def opens_session(self) -> bool:
        """Whether the turn opens its own session, with its own MCP token."""
        return self is not AgentSessionMode.CONTINUE

    @property
    def starts_conversation(self) -> bool:
        """Whether the agent's conversation starts with this turn, so the Run's agent instructions
        open it, isolated or shared (WD-1+3 F-4); a resumed one goes on from its earlier
        session's."""
        return self in {AgentSessionMode.FRESH, AgentSessionMode.ISOLATED}

    @property
    def needs_earlier_session(self) -> bool:
        """Whether the turn goes on in a session the PC must still have: refused as gone
        (`agent_session_unavailable`), it earns one replacement in a new session (T-5)."""
        return self in {AgentSessionMode.CONTINUE, AgentSessionMode.RESUME}

    @property
    def closes_after_turn(self) -> bool:
        return self in {AgentSessionMode.ISOLATED, AgentSessionMode.RESUME}


class InputPurpose(StrEnum):
    """Why a block is in the frozen input (threads.md T-4)."""

    AGENT_INSTRUCTIONS = "agent_instructions"
    HISTORY_PREAMBLE = "history_preamble"
    PENDING_MESSAGES = "pending_messages"
    STEP_INSTRUCTIONS = "step_instructions"
    """A step's own agent instructions, in its turn only; never a system message (D-2). Sent
    only to a connector that agreed `STEP_INSTRUCTIONS_FEATURE`."""
    STEP_PROMPT = "step_prompt"
    TURN_NOTE = "turn_note"


STEP_INSTRUCTIONS_FEATURE: Final = "step_instructions/1"
"""The connector takes `InputPurpose.STEP_INSTRUCTIONS` blocks (WD-1+3 D-2)."""

INPUT_PURPOSE_FEATURES: Final = MappingProxyType(
    {InputPurpose.STEP_INSTRUCTIONS: STEP_INSTRUCTIONS_FEATURE}
)
"""Input purposes added after the protocol's base, each with the feature that versions it: a
block of one goes only to a connector that agreed its feature."""


class AgentRoute(ProtocolModel):
    """Run through an agent the user is logged into (ACP)."""

    kind: Literal["agent"]
    agent_id: LocalName
    model_id: ModelIdentifier | None
    """`null` keeps the agent's default model."""
    reasoning_effort: ModelIdentifier | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """One of the reasoning efforts the agent reported (`AgentReport.reasoning_efforts`), set
    before the first prompt like the model (F106); left out keeps the agent's own. Absent
    from routes stored before it, so their bytes stay as they are."""
    preferred_reasoning_efforts: list[ModelIdentifier] = Field(
        default_factory=list, exclude_if=lambda value: not value
    )
    """"Standard"'s levels when `reasoning_effort` is unset: the preferred ones, each with
    those the agent reported below it, nearest first (`standard_effort_preference`). The PC runs the
    first its session offers, else the agent's own, and never refuses the turn for it. Set by
    the turn builder only; absent from stored settings."""


class ApiKeyRoute(ProtocolModel):
    """Run through an OpenAI-compatible API with a key kept on the PC."""

    kind: Literal["api_key"]
    route_id: LocalName
    model_id: ModelIdentifier


TurnRoute = Annotated[AgentRoute | ApiKeyRoute, Field(discriminator="kind")]


class AgentSessionRequest(ProtocolModel):
    mode: AgentSessionMode
    key: UuidV7
    resumes: UuidV7 | None = Field(default=None, exclude_if=lambda key: key is None)
    """`resume` only: the earlier session key whose conversation the agent continues. The
    connector knows the agent's own ID for it; without it, or if the agent offers neither
    `session/resume` nor `session/load`, it rejects the turn `agent_session_unavailable`
    before any provider contact."""

    @model_validator(mode="after")
    def _resumes_only_a_resume(self) -> Self:
        if (self.mode is AgentSessionMode.RESUME) != (self.resumes is not None):
            message = "`resumes` names the earlier session of a `resume` request, and only then"
            raise ValueError(message)
        return self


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


class AgentSetupKind(StrEnum):
    """Whose configuration an agent turn starts with (agent-profiles.md AP-1)."""

    EXTEND = "extend"
    """The user's own setup, then DMW's layer: "Your setup + DMW"."""
    DMW_ONLY = "dmw_only"
    """DMW's own folder for the agent, then DMW's layer: "DMW only"."""


class PermissionModeKind(StrEnum):
    """What an agent may do without asking, chosen once per Run (connector.md TA-3; Johannes,
    2 Dec 17:22: "run picks that ceiling but auto is standard"). The values are the kinds the
    carried adapters give their own modes; the connector selects the agent's mode of that
    kind. What the agent asks, the permission profile answers (CN-8)."""

    STANDARD = "standard"
    """"Ask first": the agent's mode that asks most (Claude Code Manual, Codex Read-only)."""
    AUTO_REVIEW = "auto_review"
    """"Auto", the default: the agent asks only for what it judges unsafe."""
    FULL_ACCESS = "full_access"
    """The agent's mode that never asks (Claude Code Bypass permissions, Codex Full access)."""


RUN_PERMISSION_MODES_FEATURE: Final = "run_permission_modes/1"
"""The connector applies a turn's `permission_mode` and reports the kinds each agent offers;
a connector without it runs the PC owner's own mode and gets no `permission_mode`."""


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
    permission_profile: PermissionProfileName
    agent_session: AgentSessionRequest
    input: list[InputBlock]
    input_digest: JcsDigest
    """`sha256-jcs:` of `input` (its RFC 8785 form); the connector checks it before use."""
    tools: TurnTools
    limits: TurnLimits
    mcp: McpAccess | None
    """Present for `fresh` and `isolated` sessions."""
    agent_setup: AgentSetupKind = AgentSetupKind.EXTEND
    """`dmw_only` when the turn must not use the user's own setup (AP-6): evaluation and
    batch steps, the Thread setting, or "Try with DMW only". `extend` runs with the
    agent's configured profile."""
    permission_mode: PermissionModeKind | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """The Run's permission mode (TA-3), sent only under `RUN_PERMISSION_MODES_FEATURE`."""
    draft: StepDraft | None = None
    """The step's draft file (T-3b, feature `run_boxes/1`); absent for other turns."""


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
    RESUMED = "resumed"
    """The agent continued an earlier, closed session of its own (F105)."""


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


class UsagePayer(ProtocolModel):
    """Whose use of a server key a turn counts as: the sender pays (ADR-0023, MA-C4)."""

    user_id: UuidV7
    """The user who caused the turn, a member of a group the project names for the keys."""
    key_id: UuidV7
    """The server key whose budget it counts on."""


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
    """Server keys: whose use it counts as, on which key. Absent on a connector, where the
    PC's owner pays."""

    @model_validator(mode="before")
    @classmethod
    def _without_retired_payer(cls, data: object) -> object:
        """Records made before 28 Oct 2026 name a key-use grant as the payer (`kind`,
        `grant_id`); grants are retired (MA-C4), so such a payer is read as absent."""
        if isinstance(data, dict):
            payer = data.get("payer")
            if isinstance(payer, dict) and "grant_id" in payer:
                return {**data, "payer": None}
        return data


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
    reasoning_effort: ModelIdentifier | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """The reasoning effort the session ran with, as the agent states it; absent where it
    offers none, or from connectors that predate it, so earlier turns keep their bytes."""
    gta: GtaComponent | None = None
    """API-key turns: the GTA that called the provider (ADR-0020)."""


class MemoryUse(StrEnum):
    ON = "on"
    OFF = "off"


class SkillDelivery(StrEnum):
    """How DMW's skills reached the agent (processes.md P-10)."""

    MCP = "mcp"
    FOLDER = "folder"


class PersonalInstructionFile(ProtocolModel):
    scope: Literal["user"]
    sha256: Sha256Digest
    bytes: Annotated[int, Field(ge=0)]


class PersonalSkill(ProtocolModel):
    name: ShortText
    sha256: Sha256Digest
    """Of the skill's `SKILL.md`."""


class PersonalServer(ProtocolModel):
    name: ShortText
    loaded: bool
    """`false` when it was not ticked (or the user switched it off) and so did not load."""


class PersonalPlugin(ProtocolModel):
    name: ShortText
    version: ShortText | None
    loaded: bool


class PersonalLayerRecord(ProtocolModel):
    """The user's own setup in an `extend` turn, by names, counts and digests; never
    content, paths or configuration values (agent-profiles.md AP-3)."""

    instruction_files: list[PersonalInstructionFile]
    skills: list[PersonalSkill]
    mcp_servers: list[PersonalServer]
    plugins: list[PersonalPlugin]
    hooks: dict[ShortText, Annotated[int, Field(ge=0)]]
    """Hooks per event."""
    memory_read: MemoryUse
    memory_write: Literal["off"]
    """Always off in DMW turns (AP-4)."""


class DmwSkillRecord(ProtocolModel):
    name: ShortText
    version: ShortText
    sha256: Sha256Digest | JcsDigest
    """A skill folder's digest as the server renders it (`sha256-jcs:` of its files, T-3c)."""


class DmwLayerRecord(ProtocolModel):
    instructions_sha256: Sha256Digest | None
    """The DMW instructions file in the session folder; `null` in a named workspace, where
    the connector writes nothing (AP-2)."""
    skills: list[DmwSkillRecord]
    skills_offered_by: SkillDelivery


class AgentSetupRecord(ProtocolModel):
    """What an agent turn ran with (agent-profiles.md AP-3), written by the connector."""

    setup: AgentSetupKind
    personal_layer: PersonalLayerRecord | None
    """`null` for `dmw_only`, and for an agent whose setup the connector cannot inspect."""
    dmw_layer: DmwLayerRecord
    setup_digest: JcsDigest
    """Over both layers: "same setup?" between two runs is digest equality."""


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
    agent_setup: AgentSetupRecord | None = Field(
        default=None, exclude_if=lambda setup: setup is None
    )
    """Agent turns: the setup the agent ran with (AP-3). Absent on API-key turns."""

    @model_validator(mode="after")
    def _failed_turn_names_its_problem(self) -> Self:
        if self.outcome is TurnOutcome.FAILED and self.problem is None:
            message = "a failed turn must carry its problem"
            raise ValueError(message)
        return self
