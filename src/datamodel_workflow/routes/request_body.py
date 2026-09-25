"""Bound a streamed HTTP body before multipart parsing allocates it."""

from __future__ import annotations

from fastapi import HTTPException, Request
from starlette.types import Message


def bounded_request(request: Request, *, max_bytes: int, detail: str) -> Request:
    received = 0

    async def receive() -> Message:
        nonlocal received
        message = await request.receive()
        received += len(message.get("body", b""))
        if received > max_bytes:
            raise HTTPException(413, detail)
        return message

    return Request(request.scope, receive=receive)
