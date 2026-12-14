"""Uploaded tool outputs: the files a connector sends for outputs too large for a frame
(processes.md P-7; schema/README-tool-runs.md).

A tool step that makes a corpus import produces a JSON Lines file of several megabytes. The
connector PUTs it, with the turn's upload token, before it reports the turn; the reported
value names the file by SHA-256. The file waits here, one folder per turn, until the
turn's result is recorded, and is then deleted: what was proposed from it lives on in the
change set it became.

Only a turn that is out on that connector, not yet finished, may upload, and only to an
output its request declares with an upload. Files are written to a temporary name and
renamed when complete, so a half-written upload is never read. A kind the server reads line
by line (`ValueUpload.streamed`, derived records) takes the larger streamed bound and is
read with `lines`, so memory holds one batch of lines, never the file.
"""

from __future__ import annotations

import asyncio
import hashlib
import shutil
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import UPLOADED_VALUE_KINDS
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from io import BufferedReader
    from pathlib import Path

    from dmw.content.public.process import ValueKind
    from dmw.kernel.ids import ConnectorId, TurnId
    from dmw.threads.persistence.storage import ThreadsStorage

_PARTIAL_SUFFIX: Final = ".partial"
_UPLOADING_STATES: Final = frozenset({TurnState.DISPATCHED, TurnState.RUNNING})
_LINES_PER_READ: Final = 16
"""Lines read per worker call: at most 16 lines of 2 MiB each are held at once."""
MAXIMUM_STREAMED_LINE_BYTES: Final = 2 * 1024 * 1024
"""One line of a streamed upload: a record and its JSON, with room to spare."""


@dataclass(frozen=True, slots=True)
class UploadLimits:
    """The bytes an upload may have: `whole` for a file the server reads at once, `streamed`
    for one it reads line by line (`ValueUpload.streamed`)."""

    whole: int
    streamed: int

    def of(self, kind: ValueKind) -> int | None:
        """The bound for an output of `kind`; `None` for a kind sent inline."""
        upload = UPLOADED_VALUE_KINDS.get(kind)
        if upload is None:
            return None
        return self.streamed if upload.streamed else self.whole


@dataclass(frozen=True, slots=True)
class StoredUpload:
    sha256: str
    """`sha256:` and the hexadecimal digest."""
    size_bytes: int


@final
class ToolUploads:
    __slots__ = ("_directory", "_limits", "_storage")

    def __init__(self, storage: ThreadsStorage, *, directory: Path, limits: UploadLimits) -> None:
        self._storage = storage
        self._directory = directory
        self._limits = limits

    async def receive(
        self,
        *,
        turn_id: TurnId,
        connector_id: ConnectorId,
        output: str,
        chunks: AsyncIterator[bytes],
    ) -> StoredUpload:
        """Store one output's file for a running turn; a repeat replaces the file."""
        maximum = await self._check_upload_allowed(turn_id, connector_id, output)
        folder = self._directory / str(turn_id)
        await asyncio.to_thread(folder.mkdir, parents=True, exist_ok=True)
        partial = folder / f"{output}{_PARTIAL_SUFFIX}"
        digest = hashlib.sha256()
        size = 0
        handle = await asyncio.to_thread(partial.open, "wb")
        try:
            async for chunk in chunks:
                size += len(chunk)
                _check_size(size, maximum)
                digest.update(chunk)
                await asyncio.to_thread(handle.write, chunk)
        except BaseException:
            await asyncio.to_thread(handle.close)
            await asyncio.to_thread(partial.unlink, missing_ok=True)
            raise
        await asyncio.to_thread(handle.close)
        stored = StoredUpload(sha256=f"sha256:{digest.hexdigest()}", size_bytes=size)
        await asyncio.to_thread(partial.replace, self._path(turn_id, output, stored.sha256))
        return stored

    async def keep(self, turn_id: TurnId, output: str, content: bytes) -> StoredUpload:
        """Store one output's file a built-in tool made, which the server runs: kept, read
        and discarded as a connector's upload is."""
        folder = self._directory / str(turn_id)
        await asyncio.to_thread(folder.mkdir, parents=True, exist_ok=True)
        stored = StoredUpload(
            sha256=f"sha256:{hashlib.sha256(content).hexdigest()}", size_bytes=len(content)
        )
        # Its own staging file: a reclaimed turn's earlier holder may still be writing one.
        partial = folder / f"{output}.{uuid.uuid4().hex}{_PARTIAL_SUFFIX}"
        try:
            await asyncio.to_thread(partial.write_bytes, content)
            await asyncio.to_thread(partial.replace, self._path(turn_id, output, stored.sha256))
        except BaseException:
            await asyncio.to_thread(partial.unlink, missing_ok=True)
            raise
        return stored

    async def read(self, turn_id: TurnId, output: str, sha256: str) -> bytes:
        """The uploaded file the result names; `TOOL_FAILED` if it never arrived."""
        path = self._path(turn_id, output, sha256)
        try:
            return await asyncio.to_thread(path.read_bytes)
        except FileNotFoundError as error:
            raise _missing(output, sha256, error) from error

    async def lines(self, turn_id: TurnId, output: str, sha256: str) -> AsyncIterator[bytes]:
        """The uploaded file the result names, one line at a time (without its newline), a
        few lines read per call; `TOOL_FAILED` if it never arrived or a line is too long."""
        path = self._path(turn_id, output, sha256)
        try:
            handle = await asyncio.to_thread(path.open, "rb")
        except FileNotFoundError as error:
            raise _missing(output, sha256, error) from error
        try:
            while batch := await asyncio.to_thread(_read_lines, handle):
                for line in batch:
                    yield line
        finally:
            await asyncio.to_thread(handle.close)

    async def discard(self, turn_id: TurnId) -> None:
        """Delete the turn's uploads; called once its result is recorded."""
        await asyncio.to_thread(shutil.rmtree, self._directory / str(turn_id), ignore_errors=True)

    def _path(self, turn_id: TurnId, output: str, sha256: str) -> Path:
        return self._directory / str(turn_id) / f"{output}.{sha256.removeprefix('sha256:')}"

    async def _check_upload_allowed(
        self, turn_id: TurnId, connector_id: ConnectorId, output: str
    ) -> int:
        """The bound for this upload, if the turn may make it."""
        turn = await self._storage.turns.find(turn_id)
        stored = (
            await self._storage.entries.find(turn.thread_id, turn.request_entry)
            if turn is not None
            else None
        )
        request = stored.entry().payload if stored is not None else None
        maximum = (
            self._limits.of(request.run.outputs[output])
            if isinstance(request, ToolTurnRequestedPayload) and output in request.run.outputs
            else None
        )
        if (
            turn is None
            or turn.state not in _UPLOADING_STATES
            or turn.connector_id != connector_id
            or not isinstance(request, ToolTurnRequestedPayload)
            or output not in request.run.outputs
            or request.run.outputs[output] not in UPLOADED_VALUE_KINDS
            or maximum is None
        ):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No running tool turn of this connector takes an upload for this output.",
                details={"resource_kind": "tool_upload", "turn_id": str(turn_id), "output": output},
            )
        return maximum


def _check_size(size: int, maximum: int) -> None:
    if size > maximum:
        raise DmwError(
            ErrorCode.CONTENT_LIMIT_EXCEEDED,
            f"The upload exceeds the {maximum} bytes the server takes for this output "
            "(threads.tools.maximum_upload_bytes, or maximum_streamed_upload_bytes for a "
            "streamed kind).",
            details={"setting": "threads.tools.maximum_upload_bytes", "limit": maximum},
        )


def _read_lines(handle: BufferedReader) -> list[bytes]:
    lines: list[bytes] = []
    for _ in range(_LINES_PER_READ):
        line = handle.readline(MAXIMUM_STREAMED_LINE_BYTES + 1)
        if not line:
            break
        if len(line) > MAXIMUM_STREAMED_LINE_BYTES:
            raise DmwError(
                ErrorCode.TOOL_FAILED,
                f"A line of the uploaded file is longer than {MAXIMUM_STREAMED_LINE_BYTES} bytes.",
            )
        lines.append(line.rstrip(b"\r\n"))
    return lines


def _missing(output: str, sha256: str, error: FileNotFoundError) -> DmwError:
    return DmwError(
        ErrorCode.TOOL_FAILED,
        "The tool's result names an uploaded file the server does not have.",
        details={"output": output, "sha256": sha256},
        cause=error,
    )
