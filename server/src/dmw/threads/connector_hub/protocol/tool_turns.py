"""Tool turns on the wire, behind the feature `tool_runs/1` (processes.md P-6, ADR-0015).

A tool turn is a turn like an agent turn: the same `turn.start`, `turn.accepted`,
`turn.rejected`, `turn.status`, `turn.cancel` and `turn.finished` messages, the same
journal and at-most-once rule. Only its payloads differ:

- `turn.start` carries a `ToolTurnStart`: the pinned tool file, its parameters, its input
  values (inline in the MVP; references to blobs come with the PC cache) and its limits.
- `turn.finished` carries a `ToolTurnFinished`: each output's value, the runtime that
  ran it, whether the result came from the memo, and usage of any model calls.

The server sends a `ToolTurnStart` only to a connector that listed `tool_runs/1` in its
`auth.response` and got it back in `connection.welcome`. Each payload is told apart from
the agent payload by its required `tool` or `tool_run` field.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self

from pydantic import (
    ConfigDict,
    Discriminator,
    Field,
    JsonValue,
    StringConstraints,
    Tag,
    model_validator,
)

from dmw.content import ValueKind
from dmw.threads.connector_hub.protocol.jcs import jcs_digest
from dmw.threads.connector_hub.protocol.turns import (
    ProviderContact,
    StepKey,
    TurnAttempt,
    TurnFinished,
    TurnOutcome,
    TurnStart,
    TurnUsage,
)
from dmw.threads.connector_hub.protocol.values import (
    LocalName,
    Problem,
    ProtocolModel,
    Sha256Digest,
    ShortText,
    Timestamp,
    UuidV7,
)

if TYPE_CHECKING:
    from pydantic.config import JsonDict

TOOL_RUNS_FEATURE: Final = "tool_runs/1"

ToolValueName = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,62}$")]
"""The name of a tool's input, parameter or output, as its header declares it."""

VersionReference = Annotated[
    str,
    StringConstraints(
        pattern=(
            r"^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
            r"@([0-9a-f]{40}|[0-9a-f]{64})$"
        )
    ),
]
"""`<item id>@<blob id>`: one exact item version."""

GitBlobId = Annotated[str, StringConstraints(pattern=r"^([0-9a-f]{40}|[0-9a-f]{64})$")]


class ToolRuntimeKind(StrEnum):
    NODE = "node"
    """The connector's own Node with its permission model (P-6)."""


class ToolModelUse(StrEnum):
    NONE = "none"
    EMBEDDING = "embedding"


class ToolRuntimeRoute(ProtocolModel):
    """Run an item tool in a runtime of the connector, not through an agent."""

    kind: Literal["tool_runtime"]
    runtime: ToolRuntimeKind


class ToolFile(ProtocolModel):
    """The pinned, reviewed tool version: its file, byte for byte."""

    ref: VersionReference
    blob_id: GitBlobId
    """The Git blob ID of `text`'s UTF-8 bytes; the connector checks it before running."""
    name: ToolValueName
    file_name: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,62}\.mjs$")]
    """The name the file gets in the run folder: `<tool name>.mjs`."""
    text: str


class ToolValue(ProtocolModel):
    """One input or output value of a kind (processes.md P-2)."""

    kind: ValueKind
    value: JsonValue
    digest: Sha256Digest
    """`sha256:` of the RFC 8785 (JCS) form of `value`."""


class ToolOutputDeclaration(ProtocolModel):
    kind: ValueKind


class ToolRunLimits(ProtocolModel):
    timeout_seconds: Annotated[int, Field(ge=1)]
    """Wall time; the process tree is killed when it passes (`tool_timed_out`)."""
    memory_megabytes: Annotated[int, Field(ge=16)]
    """The heap limit (`--max-old-space-size`)."""
    output_megabytes: Annotated[int, Field(ge=1)]
    """The most `out/` may hold (`tool_output_too_large`)."""


class ToolRunRequest(ProtocolModel):
    """Everything the run folder's `request.json` is made from."""

    tool: ToolFile
    runtime: ToolRuntimeKind
    model_use: ToolModelUse
    parameters: dict[ToolValueName, JsonValue]
    """Every declared parameter, defaults filled in."""
    inputs: dict[ToolValueName, ToolValue]
    outputs: dict[ToolValueName, ToolOutputDeclaration]
    """The declared outputs; the result must hold exactly these."""
    limits: ToolRunLimits
    run_digest: Sha256Digest
    """The server's part of the memo key (P-6), `tool_run_digest`: equal digests and
    equal runtime identities give equal recorded outputs. The connector adds its runtime
    identity to its memo key."""


class ToolTurnStart(ProtocolModel):
    """The `turn.start` payload of a tool turn."""

    turn_id: UuidV7
    attempt: TurnAttempt
    thread_id: UuidV7
    project_id: UuidV7
    request_entry_number: Annotated[int, Field(ge=1)]
    based_on_entry_number: Annotated[int, Field(ge=1)]
    step_key: StepKey
    """A tool turn is always a Workflow step."""
    route: ToolRuntimeRoute
    permission_profile: LocalName
    """Its `item_tools` setting decides whether reviewed item tools run at all (P-5)."""
    tool: ToolRunRequest
    input_digest: Sha256Digest
    """`sha256:` of the RFC 8785 (JCS) form of `tool`; the connector checks it before use."""


class ToolRuntimeIdentity(ProtocolModel):
    runtime: ToolRuntimeKind
    runtime_version: ShortText
    """For Node, `process.version` without the `v`: `24.3.0`."""
    sdk_version: ShortText
    """The version of `dmw-tool-sdk.mjs` the run folder held."""


class ToolRunReport(ProtocolModel):
    runtime: ToolRuntimeIdentity
    run_digest: Sha256Digest
    """Echoes the request's, so the server checks the memo key it recorded."""
    memoized: bool
    """The outputs came from the connector's memo; nothing ran."""
    outputs: dict[ToolValueName, ToolValue]
    """Every declared output when `completed`; empty otherwise."""
    usage: TurnUsage
    """Model calls through the loopback endpoint; no records for `model_use = "none"`."""


_PROBLEM_REQUIRED_WHEN_FAILED: Final[JsonDict] = {
    "if": {"properties": {"outcome": {"const": "failed"}}, "required": ["outcome"]},
    "then": {"properties": {"problem": {"type": "object"}}},
}


class ToolTurnFinished(ProtocolModel):
    """The `turn.finished` payload of a tool turn. A failure names its problem:
    `tool_timed_out`, `tool_failed` (non-zero exit or an invalid result) or
    `tool_output_too_large`."""

    model_config = ConfigDict(json_schema_extra=_PROBLEM_REQUIRED_WHEN_FAILED)

    turn_id: UuidV7
    attempt: TurnAttempt
    outcome: TurnOutcome
    tool_run: ToolRunReport
    provider_contact: ProviderContact
    """`none` for a tool that calls no model."""
    problem: Problem | None
    started_at: Timestamp
    finished_at: Timestamp

    @model_validator(mode="after")
    def _failed_turn_names_its_problem(self) -> Self:
        if self.outcome is TurnOutcome.FAILED and self.problem is None:
            message = "a failed turn must carry its problem"
            raise ValueError(message)
        return self


def tool_value_digest(value: JsonValue) -> str:
    """`digest` of a `ToolValue`."""
    return jcs_digest(value)


def tool_run_digest(
    tool: str,
    runtime: ToolRuntimeKind | str,
    parameters: dict[str, JsonValue],
    input_digests: dict[str, str],
) -> str:
    """`run_digest`: the JCS digest of `{tool, runtime, parameters, inputs}`, where `tool`
    is the tool's `VersionRef` (or `builtin:<name>@<version>`) and `inputs` maps each input
    name to its value's digest."""
    return jcs_digest(
        {
            "tool": tool,
            "runtime": str(runtime),
            "parameters": parameters,
            "inputs": dict(input_digests),
        }
    )


def tool_input_digest(tool: ToolRunRequest) -> str:
    """`input_digest` of a tool turn's `turn.start`."""
    return jcs_digest(tool.model_dump(mode="json"))


_AGENT: Final = "agent"
_TOOL: Final = "tool"


def _turn_start_variant(payload: object) -> str:
    if isinstance(payload, dict):
        return _TOOL if "tool" in payload else _AGENT
    return _TOOL if isinstance(payload, ToolTurnStart) else _AGENT


def _turn_finished_variant(payload: object) -> str:
    if isinstance(payload, dict):
        return _TOOL if "tool_run" in payload else _AGENT
    return _TOOL if isinstance(payload, ToolTurnFinished) else _AGENT


TurnStartPayload = Annotated[
    Annotated[TurnStart, Tag(_AGENT)] | Annotated[ToolTurnStart, Tag(_TOOL)],
    Discriminator(_turn_start_variant),
]
"""An agent turn, or a tool turn (feature `tool_runs/1`)."""

TurnFinishedPayload = Annotated[
    Annotated[TurnFinished, Tag(_AGENT)] | Annotated[ToolTurnFinished, Tag(_TOOL)],
    Discriminator(_turn_finished_variant),
]
"""The result of an agent turn, or of a tool turn (feature `tool_runs/1`)."""
