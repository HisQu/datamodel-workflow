"""Reading a request body only up to a limit, so an oversized request costs no memory."""

from __future__ import annotations

import asyncio
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from starlette.requests import Request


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
    request: Request, maximum_bytes: int, *, setting: str
) -> AsyncIterator[Path]:
    """Stream the request body to a temporary file on disk up to `maximum_bytes`, deleting it
    when the caller exits. Refuses a larger declared `Content-Length` before writing."""
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > maximum_bytes:
        raise _limit_exceeded(setting, maximum_bytes)
    path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(prefix="dmw-upload-", suffix=".tar", delete=False) as temp:
            path = Path(temp.name)
            size = 0
            async for chunk in request.stream():
                if not chunk:
                    continue
                size += len(chunk)
                if size > maximum_bytes:
                    raise _limit_exceeded(setting, maximum_bytes)
                await asyncio.to_thread(temp.write, chunk)
        yield path
    finally:
        if path is not None:
            path.unlink(missing_ok=True)


def _limit_exceeded(setting: str, maximum_bytes: int) -> DmwError:
    return DmwError(
        ErrorCode.CONTENT_LIMIT_EXCEEDED,
        f"The upload exceeds the limit {setting} = {maximum_bytes}.",
        details={"setting": setting, "limit": maximum_bytes},
    )
