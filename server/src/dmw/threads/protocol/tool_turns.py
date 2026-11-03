"""Tool turns on the wire, behind the feature `tool_runs/1` (processes.md P-6, ADR-0015).

A tool turn is a turn like an agent turn: the same `turn.start`, `turn.accepted`,
`turn.rejected`, `turn.status`, `turn.cancel` and `turn.finished` messages, the same
journal and at-most-once rule. Only its payloads differ:

- `turn.start` carries a `ToolTurnStart`: the pinned tool file, its parameters, its input
  values (inline in the MVP; references to blobs come with the PC cache) and its limits.
  An input of kind `workspace_file` names a file in the profile's workspace by path; the
  connector reads it there, and only if the PC owner opted in (Q-81).
- `turn.finished` carries a `ToolTurnFinished`: each output's value, the runtime that
  ran it, whether the result came from the memo, usage of any model calls, and the
  SHA-256 of every workspace file the run read.
- An output too large for a frame (a corpus import) is declared with an `upload`: the
  connector PUTs its file to `output_upload.url` with the turn's upload token before it
  reports the turn, and the output's value names the file by digest.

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

from dmw.content.public.process import ValueKind
from dmw.kernel.json_forms.rfc8785 import JcsDigest, jcs_digest
from dmw.threads.protocol.turns import (
    ProviderContact,
    StepKey,
    TurnAttempt,
    TurnFinished,
    TurnOutcome,
    TurnStart,
    TurnUsage,
)
from dmw.threads.protocol.values import (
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
SOURCE_VERSIONS_FEATURE: Final = "source_versions/1"
"""Tool inputs of kind `source_version`: the connector stages and checks one exact
commit of a hosted source (processes.md P-6)."""
SOURCE_INPUTS_FEATURE: Final = "source_inputs/1"
STATEMENT_UNITS_FEATURE: Final = "statement_units/1"
"""Frozen scope units of kind `statement`: module D's accepted instance data, one K-9
statement each, which the connector reads like any source unit (connector.md)."""
RECORD_UNITS_FEATURE: Final = "record_units/1"
"""Frozen scope units of kind `record`: module B's derived records, one per document, whose
text is the record's bytes in base64, read like any source unit (`derived_records@1`)."""
TOOL_RUNS_IN_TURN_FEATURE: Final = "tool_runs_in_turn/1"
"""`ToolTurnStart.called_in`: the agent turn whose `run_tool` call asked for the run (W2-6), whose
permission mode the run's approval follows (connector.md TA-3)."""
TOOL_MODEL_PROVISIONING_FEATURE: Final = "tool_model_provisioning/1"
"""The connector fetches a local model a tool names on the first run that needs it, after the PC
owner's consent, and reports its bytes as `model_download` progress (vector-search.md V-4). A
connector without it refuses such a run while the model is missing from its PC."""
AD_HOC_TOOL_RUN_KEY: Final = "ad_hoc"
"""The step key a `turn.start` names for a run of a tool without a step (W2-6)."""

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
    PYTHON = "python"
    """A Python interpreter in the tool's locked environment, installed with uv."""


class ToolModelUse(StrEnum):
    NONE = "none"
    EMBEDDING = "embedding"


class ToolModelLocation(StrEnum):
    LOCAL = "local"
    """Loaded from the connector's model folder and run on the host's PC."""
    API = "api"
    """An embedding API; refused until it goes through GTA (ADR-0020)."""


class ToolModelIdentity(ProtocolModel):
    """The model an embedding tool uses, as its reviewed header names it (vector-search.md
    V-4). The connector hands it to the tool in `request.json`; the tool loads exactly
    this checkpoint from `model_folder()`."""

    location: ToolModelLocation
    id: Annotated[
        str,
        StringConstraints(
            min_length=1,
            max_length=200,
            pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*(/[A-Za-z0-9_.-]+)?$",
        ),
    ]
    revision: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$")]
    """The checkpoint's full commit ID."""
    dimension: Annotated[int, Field(ge=1, le=65_536)]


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
    file_name: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,62}\.(mjs|py)$")]
    """The name the file gets in the run folder: `<tool name>` and its runtime's suffix
    (`.mjs`, `.py`)."""
    text: str


class ToolValue(ProtocolModel):
    """One input or output value of a kind (processes.md P-2)."""

    kind: ValueKind
    value: JsonValue
    digest: JcsDigest
    """`sha256-jcs:` of `value` (its RFC 8785 form)."""


class ToolOutputUploadDeclaration(ProtocolModel):
    """An output whose bulk is a file the connector uploads, not an inline value."""

    field: ToolValueName
    """The value's field that names the file: the tool writes `{"file": <path under
    out/>}` there, and the connector replaces it with `{sha256, size_bytes}` once the
    server has the bytes."""
    media_type: Annotated[str, StringConstraints(pattern=r"^[a-z]+/[a-z0-9.+-]+$")]
    maximum_bytes: Annotated[int, Field(ge=1)]


class ToolOutputDeclaration(ProtocolModel):
    kind: ValueKind
    upload: ToolOutputUploadDeclaration | None = None
    """Set for kinds whose bulk travels by upload (`corpus_import`)."""


class ToolOutputUpload(ProtocolModel):
    """A turn-scoped connector data URL and its credential (uploads or source reads)."""

    url: Annotated[str, StringConstraints(min_length=1, max_length=2000)]
    """Upload base (`PUT <url>/<output>`) or source read base (`GET` pages, `POST` misses)."""
    token: Annotated[str, StringConstraints(min_length=1, max_length=500)]
    """A bearer grant for one turn and connector; revoked when the turn is recorded.
    Never logged."""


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
    model: ToolModelIdentity | None = Field(default=None, exclude_if=lambda value: value is None)
    """The model of an embedding tool; absent for `model_use = "none"`."""
    parameters: dict[ToolValueName, JsonValue]
    """Every declared parameter, defaults filled in."""
    inputs: dict[ToolValueName, ToolValue]
    outputs: dict[ToolValueName, ToolOutputDeclaration]
    """The declared outputs; the result must hold exactly these."""
    limits: ToolRunLimits
    run_digest: JcsDigest
    """The server's part of the memo key (P-6), `tool_run_digest`: equal digests and
    equal runtime identities give equal recorded outputs. The connector adds its runtime
    identity to its memo key."""


class ToolProvenance(ProtocolModel):
    """Who wrote and who reviewed the tool version, by display name, for the PC owner's
    consent before the version first runs on their PC (security review H-1)."""

    author: ShortText | None
    """Who opened the change set that merged the version; `None` when it reached `main`
    without one (seeded content)."""
    reviewers: list[ShortText]
    """Who approved the merged head; empty when nobody did."""


MAXIMUM_LIBRARY_TOOLS: Final = 200
"""The most tool files one `ToolLibrary` lists."""

CollectionVersionReference = Annotated[
    str,
    StringConstraints(
        pattern=(
            r"^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
            r"@([0-9a-f]{40}|[0-9a-f]{64})$"
        )
    ),
]
"""`<collection id>@<commit id>`: one exact library version."""


class ToolLibraryTool(ProtocolModel):
    """One tool file of a library version, with who wrote and reviewed it."""

    tool: ToolFile
    provenance: ToolProvenance


class ToolLibrary(ProtocolModel):
    """The library version a tool version comes from, with every tool file it holds, so
    the PC owner can approve them in one decision (connector.md TA-2). The connector checks
    each file against its blob ID and reads each one's details from the file itself."""

    project_id: UuidV7
    """The library's project: what the PC owner names in an automatic-approval rule."""
    name: ShortText
    version: CollectionVersionReference
    tools: Annotated[list[ToolLibraryTool], Field(max_length=MAXIMUM_LIBRARY_TOOLS)]


class ToolTurnStart(ProtocolModel):
    """The `turn.start` payload of a tool turn."""

    turn_id: UuidV7
    attempt: TurnAttempt
    thread_id: UuidV7
    project_id: UuidV7
    request_entry_number: Annotated[int, Field(ge=1)]
    based_on_entry_number: Annotated[int, Field(ge=1)]
    step_key: StepKey
    """The Workflow step the run belongs to, or `ad_hoc` for a run of a tool without a
    step. The connector does not read it."""
    route: ToolRuntimeRoute
    permission_profile: LocalName
    """Its `item_tools` setting decides whether reviewed item tools run at all (P-5)."""
    tool: ToolRunRequest
    input_digest: JcsDigest
    """`sha256-jcs:` of `tool` (its RFC 8785 form); the connector checks it before use."""
    called_in: UuidV7 | None = Field(default=None, exclude_if=lambda value: value is None)
    """The agent turn on this connector whose `run_tool` call asked for this run: it runs in
    that turn's slot (feature `tool_runs_in_turn/1`); absent otherwise."""
    output_upload: ToolOutputUpload | None = None
    source_read: ToolOutputUpload | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """Turn-scoped authenticated source input reads: GET pages and POST missing units.
    The credential stays in the connector and is revoked with the turn's upload grant."""
    """Set when an output is declared with an `upload`. Outside `tool`, so the frozen input's
    digest does not change with each attempt's token."""
    provenance: ToolProvenance | None = None
    """Who wrote and reviewed the tool version, for the PC owner's consent; outside `tool`,
    as display names may change. `None` from a server that does not send it."""
    library: ToolLibrary | None = Field(default=None, exclude_if=lambda value: value is None)
    """The pinned library version the tool version comes from; absent for a project's own
    tool. Outside `tool`, like `provenance`."""


class ToolRuntimeIdentity(ProtocolModel):
    runtime: ToolRuntimeKind
    runtime_version: ShortText
    """For Node, `process.version` without the `v`: `24.3.0`; for Python, the
    interpreter's version: `3.13.5`."""
    sdk_version: ShortText
    """The version of the SDK the run folder held (`dmw-tool-sdk.mjs`, `dmw_tool_sdk.py`)."""
    environment_digest: Sha256Digest | None = None
    """A Python tool's installed environment: `sha256:` of its lock file (every package
    with its version and hashes). `None` for Node, which installs nothing."""
    model: ToolModelIdentity | None = Field(default=None, exclude_if=lambda value: value is None)
    """An embedding tool's model: the checkpoint the connector found in its model folder at
    admission and handed to the tool. The server checks it against the request's."""


class ToolInputFileReport(ProtocolModel):
    """A workspace file a run read: what the run's result rests on."""

    path: Annotated[str, StringConstraints(min_length=1, max_length=1000)]
    """Relative to the profile's workspace, with `/`."""
    sha256: Sha256Digest
    size_bytes: Annotated[int, Field(ge=0)]


class ToolRunReport(ProtocolModel):
    runtime: ToolRuntimeIdentity
    run_digest: JcsDigest
    """Echoes the request's, so the server checks the memo key it recorded."""
    memoized: bool
    """The outputs came from the connector's memo; nothing ran."""
    outputs: dict[ToolValueName, ToolValue]
    """Every declared output when `completed`; empty otherwise."""
    usage: TurnUsage
    """Model calls through the loopback endpoint; no records for `model_use = "none"`."""
    input_files: dict[ToolValueName, ToolInputFileReport] = Field(default_factory=dict)
    """Per `workspace_file` input, the file the connector read for it."""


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
    *,
    model: ToolModelIdentity | None,
) -> str:
    """`run_digest`: the JCS digest of `{tool, runtime, parameters, inputs}`, where `tool`
    is the tool's `VersionRef` (or `builtin:<name>@<version>`) and `inputs` maps each input
    name to its value's digest. An embedding tool's run adds `model`, its model identity
    (P-6 memo), so a run with another checkpoint never shares a memo entry."""
    fields: dict[str, JsonValue] = {
        "tool": tool,
        "runtime": str(runtime),
        "parameters": parameters,
        "inputs": dict(input_digests),
    }
    if model is not None:
        fields["model"] = model.model_dump(mode="json")
    return jcs_digest(fields)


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
