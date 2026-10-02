"""Bounded HTTP response consumption; callers own transport and authorization.

The response remains caller-owned and must be closed there. This reader applies
only the supplied byte/deadline bounds; it does not select URLs, follow redirects,
provide credentials, retry requests or introduce network policy.
"""

import time
from collections.abc import Mapping
from typing import Any, Literal, Protocol


class RawResponse(Protocol):
    """Caller-owned decoded response consumed under explicit read bounds."""

    @property
    def headers(self) -> Mapping[str, str]: ...

    @property
    def status(self) -> int: ...

    @property
    def connection(self) -> Any: ...

    def read(self, amt: int, *, decode_content: bool) -> bytes: ...


class ResponseReadError(ValueError):
    def __init__(
        self, code: Literal["invalid_length", "byte_limit", "deadline"]
    ) -> None:
        super().__init__(code)
        self.code = code


def read_http_response(
    response: RawResponse,
    *,
    deadline: float,
    max_bytes: int,
) -> tuple[int, dict[str, str], bytes]:
    """Read decoded bytes, rejecting excess size and decreasing socket deadlines."""
    headers = {key.lower(): value for key, value in response.headers.items()}
    length = headers.get("content-length")
    if length:
        try:
            count = int(length)
        except ValueError:
            raise ResponseReadError("invalid_length") from None
        if count < 0:
            raise ResponseReadError("invalid_length")
        if count > max_bytes:
            raise ResponseReadError("byte_limit")
    chunks: list[bytes] = []
    size = 0
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ResponseReadError("deadline")
        stream_socket = getattr(response.connection, "sock", None)
        if stream_socket is not None:
            stream_socket.settimeout(remaining)
        chunk = response.read(min(64 * 1024, max_bytes + 1 - size), decode_content=True)
        if not chunk:
            break
        size += len(chunk)
        if size > max_bytes:
            raise ResponseReadError("byte_limit")
        chunks.append(chunk)
    return response.status, headers, b"".join(chunks)
