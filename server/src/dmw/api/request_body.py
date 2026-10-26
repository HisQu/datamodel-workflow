"""Reading a request body only up to a limit, so an oversized request costs no memory."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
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
