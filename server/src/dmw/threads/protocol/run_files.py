"""The run folder's own files under `tool_runs/2`: what the connector writes for the tool's SDK.

The connector writes `run.json` (`dmw-run/1`) beside the server's `request.json`, and one
checked listing per staged file set under `listings/`. The SDK the server sends reads both. They
hold only this PC's paths and what the connector checked, never a credential. The models are
the protocol's, as every message is (ADR-0011): the connector generates its type from their
schema, so the file it writes and the SDK that reads it share one definition.

The run folder's layout, the connector's for every runtime: `request.json`, `run.json`, the tool
file, the SDK files, the launcher, `inputs/<input>/` (file sets and workspace copies),
`listings/<input>.jsonl`, `out/` (where the tool writes, `out/result.json` its result) and
`tmp/` (the run's temporary folder, `tmp/progress.json` its count of work done).
"""

from __future__ import annotations

from typing import Annotated, Final, Literal

from pydantic import Field

from dmw.threads.protocol.tool_runs import FileSetEntry, WorkspacePath
from dmw.threads.protocol.tool_turns import ToolValueName
from dmw.threads.protocol.values import ProtocolModel, Sha256Digest

RUN_FILE_FORMAT: Final = "dmw-run/1"

LocalPath = Annotated[str, Field(min_length=1, max_length=4096)]
"""An absolute path on the connector's PC."""


class RunWorkspace(ProtocolModel):
    """The PC owner's workspace, when they opened it to tools (Q-81)."""

    path: LocalPath
    access: Literal["read", "read_write"]


class StagedWorkspaceFile(ProtocolModel):
    """A workspace file the connector copied into the run folder and hashed while copying."""

    path: WorkspacePath
    """Relative to the workspace, with `/`."""
    sha256: Sha256Digest
    size_bytes: Annotated[int, Field(ge=0)]
    file: LocalPath
    """The copy in the run folder."""


class StagedFileSet(ProtocolModel):
    """A file set the connector staged: where its files are and where their checked listing is."""

    folder: LocalPath
    listing: LocalPath
    file_count: Annotated[int, Field(ge=0)]


class StagedFile(FileSetEntry):
    """One line of a staged listing: the entry as the connector checked it, and its file."""

    file: LocalPath


class RunFile(ProtocolModel):
    """`run.json`: this run's folders on the PC and what the connector staged."""

    format: Literal["dmw-run/1"]
    run_folder: LocalPath
    output_folder: LocalPath
    temporary_folder: LocalPath
    progress_file: LocalPath
    derived_data_folder: LocalPath
    """Derived data kept on this PC across runs, read and write."""
    model_folder: LocalPath
    """Model files fetched once per PC, read only."""
    workspace: RunWorkspace | None
    workspace_files: dict[ToolValueName, StagedWorkspaceFile]
    file_sets: dict[ToolValueName, StagedFileSet]
