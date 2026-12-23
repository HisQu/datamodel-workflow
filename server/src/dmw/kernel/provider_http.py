"""The server's one outward HTTP client: urllib in a worker thread.

It owns what every outward call shares: the time limit, the user agent, the proxy and TLS
(urllib's defaults: the environment's proxy, the system's certificates), no retries, a bounded
body, and the outcome when no usable answer comes. Redirects are not followed, so a request's
`Authorization` header never reaches another host. Bodies and headers never reach a log line
or an error; an error names the provider. A caller maps statuses and `NoAnswer` to its own
error, or uses `send`, which raises the kernel's `DEPENDENCY_UNAVAILABLE`.
"""

from __future__ import annotations

import asyncio
import http.client
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, final, override

from pydantic import BaseModel, ValidationError

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping
    from email.message import Message
    from http.client import HTTPResponse

DEFAULT_RESPONSE_LIMIT_BYTES: Final = 1024 * 1024
USER_AGENT: Final = "DMW"
"""Every outward request names DMW; GitHub refuses a request without a user agent."""


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    @override
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: object,
        code: int,
        msg: str,
        headers: Message,
        newurl: str,
    ) -> None:
        return None


@dataclass(frozen=True, slots=True)
class OutwardRequest:
    """One request as a site builds it; the kernel adds only the user agent. Its headers and
    body stay out of `repr`, so a credential never reaches a log line through it."""

    method: str
    url: str
    headers: Mapping[str, str] = field(default_factory=dict, repr=False)
    body: bytes | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class NoAnswer:
    """No usable answer: none came in time, the connection failed, the request could not be
    sent, or the body broke off or passed the bound. `error` names the failure's class
    (`TimeoutError`, `URLError`, `IncompleteRead`, `ResponseTooLarge`), never its text, which
    may quote the request's headers."""

    error: str
    timed_out: bool


@dataclass(frozen=True, slots=True)
class ProviderResponse:
    status: int
    body: bytes
    body_failure: NoAnswer | None = None
    """Why the body is not whole (it stalled, broke off or passed the bound); `body` is then
    empty. The status still stands: a refusal stays a refusal."""

    @property
    def succeeded(self) -> bool:
        return 200 <= self.status < 300

    def parsed[ModelT: BaseModel](self, model: type[ModelT], *, provider: str) -> ModelT:
        """The body as `model`, or `DEPENDENCY_UNAVAILABLE` (never echoing the body)."""
        try:
            return model.model_validate_json(self.body)
        except ValidationError:
            # Never chained: the validation error quotes the body, which may hold a token.
            raise provider_unavailable(provider) from None


def provider_unavailable(provider: str) -> DmwError:
    return DmwError(
        ErrorCode.DEPENDENCY_UNAVAILABLE,
        f"{provider} did not answer as expected; try again later.",
        details={"provider": provider},
    )


def provider_timed_out(provider: str, seconds: int) -> DmwError:
    """`provider` gave no answer within `seconds`: reason `timeout`, which a caller keeps."""
    return DmwError(
        ErrorCode.DEPENDENCY_UNAVAILABLE,
        f"{provider} did not answer within {seconds} seconds; try again in a minute.",
        details={"provider": provider, "reason": "timeout", "limit_seconds": seconds},
    )


# A header value with a line break raises ValueError quoting it; an aborted body, HTTPException.
_SEND_FAILURES: Final = (urllib.error.URLError, OSError, http.client.HTTPException, ValueError)


def _no_answer(error: Exception) -> NoAnswer:
    cause = error.reason if isinstance(error, urllib.error.URLError) else error
    return NoAnswer(type(error).__name__, timed_out=isinstance(cause, TimeoutError))


def _framed_whole(answer: HTTPResponse | urllib.error.HTTPError) -> bool:
    """Whether a read body ended where http.client's framing says it ends. http.client
    decides the framing (chunked, by its own parse of Content-Length, or until the close) and
    hands back a body cut short by a closed connection without an error; a refusal delegates
    these facts to its response. A Content-Length it could not use leaves the end unknown
    (RFC 9110 §8.6), so only a body that declared none may end at the close."""
    if getattr(answer, "chunked", False):
        return True  # its decoder raises IncompleteRead for a body that breaks off
    unread: int | None = getattr(answer, "length", None)
    if unread is not None:
        return unread == 0
    return "Content-Length" not in answer.headers


@final
class ProviderHttp:
    __slots__ = ("_opener", "_provider", "_response_limit_bytes", "_timeout_seconds")

    def __init__(
        self,
        *,
        provider: str,
        timeout_seconds: float,
        response_limit_bytes: int = DEFAULT_RESPONSE_LIMIT_BYTES,
        direct: bool = False,
    ) -> None:
        """`direct`: never through the environment's proxy, for a service on this host (the
        server's own child processes on loopback)."""
        self._provider = provider
        self._timeout_seconds = timeout_seconds
        self._response_limit_bytes = response_limit_bytes
        handlers: tuple[urllib.request.BaseHandler, ...] = (_NoRedirects(),)
        if direct:
            handlers = (*handlers, urllib.request.ProxyHandler({}))
        self._opener = urllib.request.build_opener(*handlers)

    @property
    def timeout_seconds(self) -> float:
        """The bound of each socket operation: connecting, and each read of the answer."""
        return self._timeout_seconds

    async def send(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str],
        body: bytes | None = None,
    ) -> ProviderResponse:
        """Any HTTP status with its whole body comes back; anything less raises."""
        outcome = await self.exchange(OutwardRequest(method, url, headers, body))
        if isinstance(outcome, ProviderResponse):
            if outcome.body_failure is None:
                return outcome
            outcome = outcome.body_failure
        if outcome.timed_out:
            raise provider_timed_out(self._provider, int(self._timeout_seconds))
        raise provider_unavailable(self._provider)

    async def exchange(
        self, request: OutwardRequest, *, read_body: bool = True
    ) -> ProviderResponse | NoAnswer:
        """Any HTTP status, or `NoAnswer` when none came; never raises for the network.
        `read_body=False` takes the status alone, for a caller the status answers."""
        return await asyncio.to_thread(self.exchange_blocking, request, read_body=read_body)

    def exchange_blocking(
        self, outward: OutwardRequest, *, read_body: bool = True
    ) -> ProviderResponse | NoAnswer:
        """`exchange` on the calling thread, for a caller that already runs on a worker thread
        of its own (the check engine's run thread)."""
        try:
            request = urllib.request.Request(  # noqa: S310 - configured http(s) URLs only
                outward.url,
                data=outward.body,
                method=outward.method,
                headers={**outward.headers, "User-Agent": USER_AGENT},
            )
            status, answer = self._answer(request)
        except _SEND_FAILURES as error:
            return _no_answer(error)
        try:
            with answer:
                if not read_body:
                    return ProviderResponse(status, b"")
                body = answer.read(self._response_limit_bytes + 1)
        except _SEND_FAILURES as error:
            # A refusal's body is read under the same bound as an answer's: either may stall.
            return ProviderResponse(status, b"", _no_answer(error))
        if len(body) > self._response_limit_bytes:
            return ProviderResponse(status, b"", NoAnswer("ResponseTooLarge", timed_out=False))
        if not _framed_whole(answer):
            return ProviderResponse(status, b"", NoAnswer("IncompleteRead", timed_out=False))
        return ProviderResponse(status, body)

    def _answer(
        self, request: urllib.request.Request
    ) -> tuple[int, HTTPResponse | urllib.error.HTTPError]:
        """The provider's status and answer, its body still unread; a refusal is an answer too."""
        try:
            response: HTTPResponse = self._opener.open(request, timeout=self._timeout_seconds)
        except urllib.error.HTTPError as error:
            return error.code, error
        return response.status, response
