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
    """One request as a site builds it; the kernel adds only the user agent."""

    method: str
    url: str
    headers: Mapping[str, str] = field(default_factory=dict)
    body: bytes | None = None


@dataclass(frozen=True, slots=True)
class ProviderResponse:
    status: int
    body: bytes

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


@dataclass(frozen=True, slots=True)
class NoAnswer:
    """No answer DMW can use: none came in time, the connection failed, or the body passed
    the limit. `error` names the failure's class (`TimeoutError`, `URLError`,
    `ResponseTooLarge`), never its text, which may quote the request."""

    error: str
    timed_out: bool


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


@final
class ProviderHttp:
    __slots__ = ("_opener", "_provider", "_response_limit_bytes", "_timeout_seconds")

    def __init__(
        self,
        *,
        provider: str,
        timeout_seconds: float,
        response_limit_bytes: int = DEFAULT_RESPONSE_LIMIT_BYTES,
    ) -> None:
        self._provider = provider
        self._timeout_seconds = timeout_seconds
        self._response_limit_bytes = response_limit_bytes
        self._opener = urllib.request.build_opener(_NoRedirects())

    async def send(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str],
        body: bytes | None = None,
    ) -> ProviderResponse:
        """Any HTTP status comes back as a response; only no usable answer raises."""
        outcome = await self.exchange(OutwardRequest(method, url, headers, body))
        if isinstance(outcome, NoAnswer):
            if outcome.timed_out:
                raise provider_timed_out(self._provider, int(self._timeout_seconds))
            raise provider_unavailable(self._provider)
        return outcome

    async def exchange(self, request: OutwardRequest) -> ProviderResponse | NoAnswer:
        """Any HTTP status, or `NoAnswer`; never raises for the network."""
        return await asyncio.to_thread(self._exchange, request)

    def _exchange(self, outward: OutwardRequest) -> ProviderResponse | NoAnswer:
        request = urllib.request.Request(  # noqa: S310 - configured http(s) URLs only
            outward.url,
            data=outward.body,
            method=outward.method,
            headers={**outward.headers, "User-Agent": USER_AGENT},
        )
        try:
            # A refusal's body is read under the same handler as an answer's: either may stall.
            status, answer = self._answer(request)
            with answer:
                body = answer.read(self._response_limit_bytes + 1)
        except (urllib.error.URLError, OSError) as error:
            cause = error.reason if isinstance(error, urllib.error.URLError) else error
            return NoAnswer(type(error).__name__, timed_out=isinstance(cause, TimeoutError))
        if len(body) > self._response_limit_bytes:
            return NoAnswer("ResponseTooLarge", timed_out=False)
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
