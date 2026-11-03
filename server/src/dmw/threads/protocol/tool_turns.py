"""What a tool run is made of, on the wire and in the server's records (processes.md P-6,
ADR-0015): the tool file, its runtime and model, its limits, who wrote and reviewed it, the
library it comes from, the values it reads and writes, and the runtime that ran it.

The messages that carry them are `tool_runs/2`'s (`tool_runs.py`). `tool_runs/1`'s tool turns,
which sent inputs inline by content kind, are retired (decision O-1, 3 Nov).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Final, Literal

from pydantic import Field, JsonValue, StringConstraints

from dmw.content.public.process import ValueKind
from dmw.kernel.json_forms.rfc8785 import JcsDigest, jcs_digest
from dmw.threads.protocol.values import ProtocolModel, Sha256Digest, ShortText, UuidV7

TOOL_RUNS_IN_TURN_FEATURE: Final = "tool_runs_in_turn/1"
"""`ToolRunStart.called_in`: the agent turn whose `run_tool` call asked for the run (W2-6), whose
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


class ToolOutputUpload(ProtocolModel):
    """A turn-scoped connector data URL and its credential (uploads or file set reads)."""

    url: Annotated[str, StringConstraints(min_length=1, max_length=2000)]
    """Upload base (`PUT <url>/<output>`) or file set read base (`GET` pages, `POST` files)."""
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
