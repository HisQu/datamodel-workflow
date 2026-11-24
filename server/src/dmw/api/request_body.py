"""Reading a request body only up to a limit, so an oversized request costs no memory."""

from __future__ import annotations

import asyncio
import logging
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.public.git_host import require_free_disk
from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from starlette.requests import Request

    from dmw.content.public.git_host import UploadLimits

_logger: Final = logging.getLogger(__name__)
_STAGED_PREFIX: Final = "dmw-upload-"
_STAGED_SUFFIX: Final = ".tar"
_SETTINGS: Final = "content.hosting."
_SIZE_CAP: Final = "maximum_upload_bytes"
_RECEIVE_DEADLINE: Final = "upload_receive_deadline_seconds"


class _StagingBudget:
    """Process-wide count and byte reservation of the uploads being received."""

    __slots__ = ("_active", "_reserved")

    def __init__(self) -> None:
        self._active = 0
        self._reserved = 0

    def admit(self, amount: int, limits: UploadLimits) -> None:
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
        self.reserve(amount, limits)
        self._active += 1

    def reserve(self, amount: int, limits: UploadLimits) -> None:
        if self._reserved + amount > limits.staging_bytes:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                "Uploads being received together exceed the staging limit.",
                details={
                    "setting": f"{_SETTINGS}upload_staging_bytes",
                    "limit": limits.staging_bytes,
                },
            )
        self._reserved += amount

    def release(self, amount: int) -> None:
        self._reserved = max(0, self._reserved - amount)

    def leave(self, amount: int) -> None:
        self.release(amount)
        self._active = max(0, self._active - 1)


_UPLOAD_STAGING_BUDGET: Final = _StagingBudget()


def remove_staged_uploads(directory: Path) -> None:
    """At start-up, before any upload: remove the staged bodies a stopped process left in
    `directory`, which holds staged uploads only, and only files named as this module names
    them."""
    for left in directory.glob(f"{_STAGED_PREFIX}*{_STAGED_SUFFIX}"):
        if left.is_file():
            left.unlink(missing_ok=True)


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
    request: Request, limits: UploadLimits, staging_directory: Path
) -> AsyncIterator[Path]:
    """Stream the request body to a file in `staging_directory` up to `limits.maximum_bytes`.
    Before the file is opened, the upload is admitted (count and bytes of the uploads being
    received) and the disk must keep its free-space floor; the whole body must arrive within
    the receive deadline. The file is removed and the admission given back on every exit."""
    declared = request.headers.get("content-length", "")
    declared_bytes = int(declared) if declared.isdigit() else None
    if declared_bytes is not None and declared_bytes > limits.maximum_bytes:
        raise _limit_exceeded(_SIZE_CAP, limits.maximum_bytes)
    reserved = declared_bytes if declared_bytes is not None else limits.maximum_bytes
    _UPLOAD_STAGING_BUDGET.admit(reserved, limits)
    path: Path | None = None
    size = 0
    try:
        await asyncio.to_thread(_ready_to_stage, staging_directory, reserved, limits)
        try:
            async with asyncio.timeout(limits.receive_deadline_seconds):
                with tempfile.NamedTemporaryFile(
                    prefix=_STAGED_PREFIX,
                    suffix=_STAGED_SUFFIX,
                    dir=staging_directory,
                    delete=False,
                ) as temp:
                    path = Path(temp.name)
                    async for chunk in request.stream():
                        if not chunk:
                            continue
                        size += len(chunk)
                        if size > limits.maximum_bytes:
                            raise _limit_exceeded(_SIZE_CAP, limits.maximum_bytes)
                        if size > reserved:
                            _UPLOAD_STAGING_BUDGET.reserve(size - reserved, limits)
                            reserved = size
                        await finish_despite_cancellation(asyncio.to_thread(temp.write, chunk))
        except TimeoutError:
            raise _limit_exceeded(_RECEIVE_DEADLINE, limits.receive_deadline_seconds) from None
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
            _UPLOAD_STAGING_BUDGET.leave(reserved)


def _ready_to_stage(directory: Path, incoming_bytes: int, limits: UploadLimits) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    require_free_disk(directory, incoming_bytes, limits)


def _limit_exceeded(setting: str, limit: int) -> DmwError:
    return DmwError(
        ErrorCode.CONTENT_LIMIT_EXCEEDED,
        f"The upload exceeds the limit {_SETTINGS}{setting} = {limit}.",
        details={"setting": f"{_SETTINGS}{setting}", "limit": limit},
    )
