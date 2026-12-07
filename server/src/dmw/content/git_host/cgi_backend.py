"""Runs Git's own `git http-backend` as a CGI process for one smart-HTTP request.

DMW authorizes the request first (module A) and decides the push policy (B); this module
only moves bytes between the HTTP request and Git. It never gives the process more than
the CGI variables below, bounds the request body, and kills the process, with what it
started, on a timeout or when the caller goes away. The request body reaches Git whole
before the answer streams; the answer then streams, so a large clone never sits in memory.
"""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.git_host.git_processes import (
    OWN_PROCESS_GROUP,
    git_process_environment,
    kill_with_children,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Sequence
    from pathlib import Path

_READ_SIZE: Final = 65536
_HEADER_LIMIT: Final = 16384
_FORWARDED_HEADERS: Final = frozenset({"content-type", "cache-control", "expires", "pragma"})


@dataclass(frozen=True, slots=True)
class BackendRequest:
    git_executable: str
    projects_root: Path
    path_info: str
    """`/<repository id>.git/info/refs`, and so on."""
    method: str
    query_string: str
    content_type: str | None
    content_encoding: str | None
    remote_user: str
    git_namespace: str | None
    git_settings: Sequence[tuple[str, str]]
    """Passed as `git -c key=value` (a key may repeat); they reach upload-pack and
    receive-pack too."""
    maximum_body_bytes: int
    timeout_seconds: float


@dataclass(slots=True)
class BackendResponse:
    status: int
    headers: list[tuple[str, str]]
    body: AsyncIterator[bytes]


async def run_http_backend(
    request: BackendRequest, body_prefix: bytes, body_rest: AsyncIterator[bytes] | None
) -> BackendResponse:
    """Start the backend, feed it `body_prefix` then `body_rest`, and return once the CGI
    headers arrived and the body is fed: an ASGI server's disconnect listener starts with the
    response and takes the request's messages from then on, so Git would wait for a body
    that never ends (Starlette below ASGI 2.4). Exhaust `body` to finish (or cancel it,
    which kills the process)."""
    command = [request.git_executable]
    for key, value in request.git_settings:
        command += ["-c", f"{key}={value}"]
    command.append("http-backend")
    process = await asyncio.create_subprocess_exec(
        *command,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=_environment(request),
        start_new_session=OWN_PROCESS_GROUP,  # A kill reaches `upload-pack` and its children.
    )
    assert process.stdin is not None  # noqa: S101 - PIPE was requested
    assert process.stdout is not None  # noqa: S101
    assert process.stderr is not None  # noqa: S101
    feeder = asyncio.create_task(_feed(process.stdin, body_prefix, body_rest, request))
    stderr_reader = asyncio.create_task(process.stderr.read())
    try:
        async with asyncio.timeout(request.timeout_seconds):
            status, headers, first_chunk = await _read_headers(process.stdout)
            first_chunk += await _read_until_fed(process.stdout, feeder)
    except BaseException:
        await _kill(process, feeder, stderr_reader)
        raise

    async def body() -> AsyncIterator[bytes]:
        try:
            if first_chunk:
                yield first_chunk
            async with asyncio.timeout(request.timeout_seconds):
                while chunk := await process.stdout.read(_READ_SIZE):  # type: ignore[union-attr]
                    yield chunk
                await process.wait()
        finally:
            await _kill(process, feeder, stderr_reader)

    return BackendResponse(status=status, headers=headers, body=body())


async def _feed(
    stdin: asyncio.StreamWriter,
    prefix: bytes,
    rest: AsyncIterator[bytes] | None,
    request: BackendRequest,
) -> None:
    """Write the request body to Git, refusing more than the limit."""
    written = 0
    try:
        stdin.write(prefix)
        written += len(prefix)
        if rest is not None:
            async for chunk in rest:
                written += len(chunk)
                if written > request.maximum_body_bytes:
                    raise DmwError(
                        ErrorCode.CONTENT_LIMIT_EXCEEDED,
                        "The request is larger than this host accepts.",
                        details={"limit_bytes": request.maximum_body_bytes},
                    )
                stdin.write(chunk)
                await stdin.drain()
    except (ConnectionResetError, BrokenPipeError):
        return  # Git stopped reading; its own answer says why.
    finally:
        with contextlib.suppress(ConnectionResetError, BrokenPipeError, OSError):
            stdin.close()


async def _read_until_fed(stdout: asyncio.StreamReader, feeder: asyncio.Task[None]) -> bytes:
    """What Git writes while its request body is still fed, so it never blocks on a full
    pipe; raises what feeding raised. Git answers after reading its request, so this is
    little."""
    written = b""
    while not feeder.done():
        reading = asyncio.ensure_future(stdout.read(_READ_SIZE))
        await asyncio.wait((feeder, reading), return_when=asyncio.FIRST_COMPLETED)
        if not reading.done():
            reading.cancel()  # A read waiting for data takes none when cancelled.
            with contextlib.suppress(asyncio.CancelledError):
                await reading
            break
        chunk = reading.result()
        if not chunk:
            break
        written += chunk
    await feeder
    return written


async def _read_headers(stdout: asyncio.StreamReader) -> tuple[int, list[tuple[str, str]], bytes]:
    buffer = b""
    while True:
        for separator in (b"\r\n\r\n", b"\n\n"):
            index = buffer.find(separator)
            if index >= 0:
                head, rest = buffer[:index], buffer[index + len(separator) :]
                return (*_parse_headers(head), rest)
        if len(buffer) > _HEADER_LIMIT:
            raise DmwError(ErrorCode.CONTENT_STORE_FAILED, "Git's answer had no header end.")
        chunk = await stdout.read(_READ_SIZE)
        if not chunk:
            raise DmwError(ErrorCode.CONTENT_STORE_FAILED, "Git ended without an answer.")
        buffer += chunk


def _parse_headers(head: bytes) -> tuple[int, list[tuple[str, str]]]:
    status = 200
    headers: list[tuple[str, str]] = []
    for raw_line in head.decode("latin-1").splitlines():
        name, _, value = raw_line.partition(":")
        name, value = name.strip(), value.strip()
        if name.lower() == "status":
            status = int(value.split(" ", maxsplit=1)[0])
        elif name.lower() in _FORWARDED_HEADERS:
            headers.append((name, value))
    return status, headers


async def _kill(process: asyncio.subprocess.Process, *tasks: asyncio.Task[object]) -> None:
    kill_with_children(process)
    with contextlib.suppress(Exception):
        await process.wait()
    for task in tasks:
        if not task.done():
            task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task


def _environment(request: BackendRequest) -> dict[str, str]:
    environment = git_process_environment()
    environment |= {
        "GIT_PROJECT_ROOT": str(request.projects_root),
        "GIT_HTTP_EXPORT_ALL": "1",
        "REQUEST_METHOD": request.method,
        "PATH_INFO": request.path_info,
        "QUERY_STRING": request.query_string,
        "REMOTE_USER": request.remote_user,
        "REMOTE_ADDR": "127.0.0.1",
        "GATEWAY_INTERFACE": "CGI/1.1",
        "SERVER_PROTOCOL": "HTTP/1.1",
    }
    if request.content_type is not None:
        environment["CONTENT_TYPE"] = request.content_type
    if request.content_encoding is not None:
        environment["HTTP_CONTENT_ENCODING"] = request.content_encoding
    if request.git_namespace is not None:
        environment["GIT_NAMESPACE"] = request.git_namespace
    return environment
