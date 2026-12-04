"""Reading a request body only up to a limit, so an oversized request costs no memory."""

from __future__ import annotations

import asyncio
import logging
import re
import stat
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from starlette.requests import Request

    from dmw.content.public.git_host import DiskHeadroom, UploadLimits

_logger: Final = logging.getLogger(__name__)
STAGING_FOLDER: Final = "upload-staging"
"""Inside the repositories' root, on the disk the upload is published to; holds nothing but
staged upload bodies."""
_STAGED_PREFIX: Final = "dmw-upload-"
_STAGED_SUFFIX: Final = ".tar"
_STAGED_NAME: Final = re.compile(r"dmw-upload-[a-z0-9_]{8}\.tar")
"""What `tempfile` names a staged body: the prefix, eight random characters, the suffix."""
_SETTINGS: Final = "content.hosting."
_SIZE_CAP: Final = "maximum_upload_bytes"
_RECEIVE_DEADLINE: Final = "upload_receive_deadline_seconds"
_STAGING_ALLOCATION: Final = 1024 * 1024
"""Beyond a body's own bytes: the file's blocks and its metadata on the staging disk."""


class _StagingBudget:
    """Process-wide count and byte reservation of the uploads being received. The bytes are
    promised to the disk's headroom as well, in the same decision."""

    __slots__ = ("_active", "_reserved")

    def __init__(self) -> None:
        self._active = 0
        self._reserved = 0

    def admit(self, amount: int, limits: UploadLimits, disk: DiskHeadroom) -> None:
        """One more upload with `amount` bytes reserved; `leave` gives both back."""
        if self._active >= limits.maximum_active:
            raise DmwError(
                ErrorCode.RATE_LIMITED,
                "Other uploads are being received. Try again when they are done.",
                details={
                    "setting": f"{_SETTINGS}maximum_active_uploads",
                    "limit": limits.maximum_active,
                },
            )
        self.reserve(amount, limits, disk, allocation=_STAGING_ALLOCATION)
        self._active += 1

    def reserve(
        self, amount: int, limits: UploadLimits, disk: DiskHeadroom, *, allocation: int = 0
    ) -> None:
        if self._reserved + amount > limits.staging_bytes:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                "Uploads being received together exceed the staging limit.",
                details={
                    "setting": f"{_SETTINGS}upload_staging_bytes",
                    "limit": limits.staging_bytes,
                },
            )
        disk.claim(amount + allocation)
        self._reserved += amount

    def release(self, amount: int) -> None:
        self._reserved = max(0, self._reserved - amount)

    def leave(self, amount: int) -> None:
        self.release(amount)
        self._active = max(0, self._active - 1)


_UPLOAD_STAGING_BUDGET: Final = _StagingBudget()


def remove_staged_uploads(disk: DiskHeadroom) -> None:
    """At start-up, before any upload: remove the staged bodies a stopped process left in the
    staging folder, only regular files named as `tempfile` names them here, never through a
    link; a linked staging folder is left alone. One that cannot be removed is logged and
    left; the start goes on."""
    staging = disk.directory / STAGING_FOLDER
    if staging.is_symlink() or staging.is_junction() or not staging.is_dir():
        return
    for left in staging.glob(f"{_STAGED_PREFIX}*{_STAGED_SUFFIX}"):
        if not _STAGED_NAME.fullmatch(left.name):
            continue
        try:
            if stat.S_ISREG(left.lstat().st_mode):
                left.unlink(missing_ok=True)
        except OSError:
            _logger.warning("A staged upload left by a stopped server stays", exc_info=True)


async def bounded_body(request: Request, maximum_bytes: int) -> bytes | None:
    """The body, or `None` once it exceeds `maximum_bytes`; a larger declared
    `Content-Length` is refused before anything is read."""
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > maximum_bytes:
        return None
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > maximum_bytes:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


async def bounded_import_body(request: Request, maximum_bytes: int) -> bytes:
    """An import's or upload's body, up to `content.maximum_import_bytes`; beyond it,
    `content_limit_exceeded`."""
    body = await bounded_body(request, maximum_bytes)
    if body is None:
        raise DmwError(
            ErrorCode.CONTENT_LIMIT_EXCEEDED,
            f"The import exceeds the limit content.maximum_import_bytes = {maximum_bytes}.",
            details={"setting": "content.maximum_import_bytes", "limit": maximum_bytes},
        )
    return body


@asynccontextmanager
async def bounded_streamed_body(
    request: Request, limits: UploadLimits, disk: DiskHeadroom
) -> AsyncIterator[Path]:
    """Stream the request body to a file in `disk`'s staging folder up to
    `limits.maximum_bytes`. Before the file is opened, the upload is admitted in one decision:
    the count and bytes of the uploads being received, and the disk's free-space floor with
    every other upload's promise. The promise holds until the file is removed. The whole body
    must arrive within the receive deadline. The file is removed and the admission given back
    on every exit."""
    declared = request.headers.get("content-length", "")
    declared_bytes = int(declared) if declared.isdigit() else None
    if declared_bytes is not None and declared_bytes > limits.maximum_bytes:
        raise _limit_exceeded(_SIZE_CAP, limits.maximum_bytes)
    reserved = declared_bytes if declared_bytes is not None else limits.maximum_bytes
    _UPLOAD_STAGING_BUDGET.admit(reserved, limits, disk)
    claimed = reserved + _STAGING_ALLOCATION
    path: Path | None = None
    size = 0
    try:
        staging = disk.directory / STAGING_FOLDER
        await asyncio.to_thread(staging.mkdir, parents=True, exist_ok=True)
        try:
            async with asyncio.timeout(limits.receive_deadline_seconds):
                with tempfile.NamedTemporaryFile(
                    prefix=_STAGED_PREFIX, suffix=_STAGED_SUFFIX, dir=staging, delete=False
                ) as temp:
                    path = Path(temp.name)
                    async for chunk in request.stream():
                        if not chunk:
                            continue
                        size += len(chunk)
                        if size > limits.maximum_bytes:
                            raise _limit_exceeded(_SIZE_CAP, limits.maximum_bytes)
                        if size > reserved:
                            _UPLOAD_STAGING_BUDGET.reserve(size - reserved, limits, disk)
                            claimed += size - reserved
                            reserved = size
                        # A write the deadline interrupts ends first: its bytes reach the disk.
                        await finish_despite_cancellation(asyncio.to_thread(temp.write, chunk))
        except TimeoutError:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                "The upload did not arrive in time: "
                f"{_SETTINGS}{_RECEIVE_DEADLINE} = {limits.receive_deadline_seconds}.",
                details={
                    "setting": f"{_SETTINGS}{_RECEIVE_DEADLINE}",
                    "limit": limits.receive_deadline_seconds,
                    "rule": "receive_deadline",
                },
            ) from None
        if size < reserved:
            _UPLOAD_STAGING_BUDGET.release(reserved - size)
            reserved = size
        yield path
    finally:
        try:
            if path is not None:
                path.unlink(missing_ok=True)
        except OSError:
            # The next start removes it (`remove_staged_uploads`); the admission goes back now.
            _logger.warning("A staged upload could not be removed", exc_info=True)
        finally:
            disk.release(claimed)
            _UPLOAD_STAGING_BUDGET.leave(reserved)


def _limit_exceeded(setting: str, limit: int) -> DmwError:
    return DmwError(
        ErrorCode.CONTENT_LIMIT_EXCEEDED,
        f"The upload exceeds the limit {_SETTINGS}{setting} = {limit}.",
        details={"setting": f"{_SETTINGS}{setting}", "limit": limit},
    )
