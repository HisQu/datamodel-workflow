"""Tool runs on the wire as files, behind the feature `tool_runs/2` (Johannes, 3 Nov 2026: "The
connector needs to be agnostic for any tooling"; the tool-agnostic connector design, shape A).

The server sends everything a run needs: the tool file, the tool SDK (versioned with the server),
the `request.json` that SDK reads, and each frozen input as a file set named by content digest.
The connector checks every file against this payload, stages it into the run folder, adds its own
`run.json` and runs the tool in its sandbox. It interprets nothing it stages: no content kind,
value kind, input format or SDK function is known to it.

A `turn.start` of this kind is a `ToolRunStart`, told apart from an agent turn and a `tool_runs/1`
turn (`ToolTurnStart`) by its required `run`; its result is a `ToolRunFinished`, told apart by
`run_report`. Neither is sent to a connector that did not agree to `tool_runs/2`.
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Final, Self

from pydantic import (
    AfterValidator,
    ConfigDict,
    Field,
    JsonValue,
    StringConstraints,
    model_validator,
)

from dmw.kernel.json_forms.rfc8785 import JcsDigest, jcs_digest, jcs_text
from dmw.threads.protocol.tool_turns import (
    ToolFile,
    ToolInputFileReport,
    ToolLibrary,
    ToolModelIdentity,
    ToolModelUse,
    ToolOutputUpload,
    ToolOutputUploadDeclaration,
    ToolProvenance,
    ToolRunLimits,
    ToolRuntimeIdentity,
    ToolRuntimeKind,
    ToolRuntimeRoute,
    ToolValueName,
)
from dmw.threads.protocol.turns import (
    ProviderContact,
    StepKey,
    TurnAttempt,
    TurnOutcome,
    TurnUsage,
)
from dmw.threads.protocol.values import (
    PermissionProfileName,
    Problem,
    ProtocolModel,
    Timestamp,
    UuidV7,
)

if TYPE_CHECKING:
    from pydantic.config import JsonDict

TOOL_RUNS_V2_FEATURE: Final = "tool_runs/2"
"""Tool runs as files: the payloads in this module (connector-protocol.md, Versioning and
features). It retires `tool_runs/1` and the input features that came with it."""

MAXIMUM_SDK_FILES: Final = 8
MAXIMUM_SDK_BYTES: Final = 512 * 1024
MAXIMUM_LABEL_BYTES: Final = 4 * 1024
MAXIMUM_PATH_BYTES: Final = 1024
MAXIMUM_PATH_SEGMENTS: Final = 32
MAXIMUM_SEGMENT_BYTES: Final = 255
FILE_SET_PAGE_ENTRIES: Final = 2000
"""The most entries one listing page holds."""
FILE_CONTENTS_PAGE_FILES: Final = 128
"""The most files one contents page holds."""
FILE_CONTENTS_PAGE_BYTES: Final = 4 * 1024 * 1024
"""The most file bytes one contents page holds, before base64."""

WorkspacePath = Annotated[str, StringConstraints(min_length=1, max_length=1000)]
"""A file's path relative to the PC owner's workspace, with `/`."""

SdkFileName = Annotated[str, StringConstraints(pattern=r"^dmw[_-][a-z0-9_-]{0,58}\.(py|mjs)$")]
"""An SDK file's name in the run folder: one lowercase file name, never a path, starting with
`dmw` so it shadows no standard module, ending in its runtime's tool suffix."""

FileDigest = Annotated[
    str,
    StringConstraints(
        pattern=r"^(sha256:[0-9a-f]{64}|git-blob-sha1:[0-9a-f]{40}|git-blob-sha256:[0-9a-f]{64})$"
    ),
]
"""A file's bytes by content address: their SHA-256, or the Git blob ID of a file a frozen source
version holds, which the receiver computes the same way from the bytes."""

_FORBIDDEN_IN_SEGMENT: Final = re.compile(r"[\\:\x00-\x1f\x7f]")


def _plain_relative_path(path: str) -> str:
    segments = path.split("/")
    if (
        len(path.encode()) > MAXIMUM_PATH_BYTES
        or len(segments) > MAXIMUM_PATH_SEGMENTS
        or any(
            segment in {"", ".", ".."}
            or len(segment.encode()) > MAXIMUM_SEGMENT_BYTES
            or _FORBIDDEN_IN_SEGMENT.search(segment) is not None
            for segment in segments
        )
    ):
        message = "A file set path is 1 to 32 plain segments joined by '/'."
        raise ValueError(message)
    return path


FileSetPath = Annotated[str, AfterValidator(_plain_relative_path)]
"""A file's place in its input folder: plain segments joined by `/`. The connector checks it
again, with the rules of its own file system."""


def _small_label(label: JsonValue) -> JsonValue:
    if len(jcs_text(label).encode()) > MAXIMUM_LABEL_BYTES:
        message = "A file set label is at most 4 KiB of canonical JSON."
        raise ValueError(message)
    return label


class SdkFile(ProtocolModel):
    name: SdkFileName
    text: str


class ToolRunSdk(ProtocolModel):
    """The tool SDK the run imports, as the server's lock records it."""

    version: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    files: Annotated[list[SdkFile], Field(min_length=1, max_length=MAXIMUM_SDK_FILES)]

    @model_validator(mode="after")
    def _bounded(self) -> Self:
        if len({file.name for file in self.files}) != len(self.files):
            message = "An SDK names each file once."
            raise ValueError(message)
        if sum(len(file.text.encode()) for file in self.files) > MAXIMUM_SDK_BYTES:
            message = "An SDK is at most 512 KiB."
            raise ValueError(message)
        return self


class ToolRunRequestFile(ProtocolModel):
    """`request.json` as the server wrote it, for the SDK it sends; the connector writes these
    bytes and never parses them."""

    text: str


class FileSetReference(ProtocolModel):
    """A frozen input as files: how many, how large, and the digest of their listing, which the
    connector reads in pages and checks against it."""

    digest: Annotated[str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")]
    """`sha256:` over each listing entry's RFC 8785 form and a line feed, in order."""
    file_count: Annotated[int, Field(ge=0)]
    total_bytes: Annotated[int, Field(ge=0)]


class ToolRunOutputDeclaration(ProtocolModel):
    """A declared output: its name is the key; its kind is the server's to apply."""

    upload: ToolOutputUploadDeclaration | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """Set when the output's bulk is a file the connector uploads."""


class ToolRun(ProtocolModel):
    """Everything one run needs, as files and limits. `input_digest` covers all of it."""

    tool: ToolFile
    runtime: ToolRuntimeKind
    model_use: ToolModelUse
    model: ToolModelIdentity | None = Field(default=None, exclude_if=lambda value: value is None)
    limits: ToolRunLimits
    run_digest: JcsDigest
    outputs: dict[ToolValueName, ToolRunOutputDeclaration]
    sdk: ToolRunSdk
    request: ToolRunRequestFile
    workspace_files: dict[ToolValueName, WorkspacePath]
    """Inputs the connector copies from the PC owner's workspace, by input name."""
    file_sets: dict[ToolValueName, FileSetReference]


class ToolApproval(StrEnum):
    """Whether a new tool or SDK version runs on this PC without asking: its owner's setting in
    the web app (Johannes, 3 Nov 18:47; built provisionally, awaiting acceptance). The PC
    follows the server's word: it prompts nothing itself."""

    AUTOMATIC = "automatic"
    """Runs without asking; a version its owner declined stays declined."""
    ASK_IN_APP = "ask_in_app"
    """Asks in the web app's Run (TA-6), as the agent's permission mode decides (TA-3)."""


class ToolRunStart(ProtocolModel):
    """The `turn.start` payload of a tool run (`tool_runs/2`)."""

    turn_id: UuidV7
    attempt: TurnAttempt
    thread_id: UuidV7
    project_id: UuidV7
    request_entry_number: Annotated[int, Field(ge=1)]
    based_on_entry_number: Annotated[int, Field(ge=1)]
    step_key: StepKey
    route: ToolRuntimeRoute
    permission_profile: PermissionProfileName
    run: ToolRun
    input_digest: JcsDigest
    """`sha256-jcs:` of `run`; the connector checks it before use."""
    approval: ToolApproval
    """The PC owner's tool approval setting at this attempt; outside `run`, as it may change."""
    called_in: UuidV7 | None = Field(default=None, exclude_if=lambda value: value is None)
    output_upload: ToolOutputUpload | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    file_read: ToolOutputUpload | None = Field(default=None, exclude_if=lambda value: value is None)
    """Turn-scoped reads of the file sets; outside `run`, as its token changes per attempt."""
    provenance: ToolProvenance | None = Field(default=None, exclude_if=lambda value: value is None)
    library: ToolLibrary | None = Field(default=None, exclude_if=lambda value: value is None)


class ToolRunRuntimeIdentity(ToolRuntimeIdentity):
    """The runtime that ran the tool, with the SDK it staged by version and digest."""

    sdk_digest: JcsDigest | None = Field(default=None, exclude_if=lambda value: value is None)
    """`sha256-jcs:` of `{file name: "sha256:<its bytes>"}` over the SDK files the connector
    staged (`sdk_digest`); absent for a run that ended before it staged them. A completed run
    without it, or with another, is failed by the server."""


class ToolRunOutput(ProtocolModel):
    """One output's value as the tool wrote it."""

    value: JsonValue
    digest: JcsDigest
    """`sha256-jcs:` of `value`."""


class RunReport(ProtocolModel):
    runtime: ToolRunRuntimeIdentity
    run_digest: JcsDigest
    memoized: bool
    outputs: dict[ToolValueName, ToolRunOutput]
    usage: TurnUsage
    input_files: dict[ToolValueName, ToolInputFileReport] = Field(default_factory=dict)


_PROBLEM_REQUIRED_WHEN_FAILED: Final[JsonDict] = {
    "if": {"properties": {"outcome": {"const": "failed"}}, "required": ["outcome"]},
    "then": {"properties": {"problem": {"type": "object"}}},
}


class ToolRunFinished(ProtocolModel):
    """The `turn.finished` payload of a tool run (`tool_runs/2`)."""

    model_config = ConfigDict(json_schema_extra=_PROBLEM_REQUIRED_WHEN_FAILED)

    turn_id: UuidV7
    attempt: TurnAttempt
    outcome: TurnOutcome
    run_report: RunReport
    provider_contact: ProviderContact
    problem: Problem | None
    started_at: Timestamp
    finished_at: Timestamp

    @model_validator(mode="after")
    def _failed_run_names_its_problem(self) -> Self:
        if self.outcome is TurnOutcome.FAILED and self.problem is None:
            message = "a failed turn must carry its problem"
            raise ValueError(message)
        return self


class FileSetEntry(ProtocolModel):
    path: FileSetPath
    digest: FileDigest
    size_bytes: Annotated[int, Field(ge=0)]
    label: Annotated[JsonValue, AfterValidator(_small_label)] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """What the server says about the file, passed through to the SDK unread."""


class FileSetPage(ProtocolModel):
    """One page of a file set's listing, in path order."""

    digest: Annotated[str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")]
    file_count: Annotated[int, Field(ge=0)]
    offset: Annotated[int, Field(ge=0)]
    next_offset: Annotated[int, Field(ge=1)] | None
    entries: Annotated[list[FileSetEntry], Field(max_length=FILE_SET_PAGE_ENTRIES)]


class FileContentsRead(ProtocolModel):
    paths: Annotated[list[FileSetPath], Field(min_length=1, max_length=FILE_CONTENTS_PAGE_FILES)]


class FileContent(ProtocolModel):
    path: FileSetPath
    base64: str


class FileContentsPage(ProtocolModel):
    """As many of the asked-for files as fit a page, in the order asked; at least one."""

    files: list[FileContent]


def file_set_line(entry: FileSetEntry) -> str:
    """One line of a file set's digest: the entry's RFC 8785 form and a line feed."""
    return jcs_text(entry.model_dump(mode="json")) + "\n"


def tool_run_input_digest(run: ToolRun) -> str:
    """`input_digest` of a `ToolRunStart`."""
    return jcs_digest(run.model_dump(mode="json"))


def sdk_digest(file_digests: dict[str, str]) -> str:
    """The identity of an SDK by its files' `sha256:` digests, by name: what the connector
    reports and the PC owner approves (T-1)."""
    return jcs_digest(dict(file_digests))
