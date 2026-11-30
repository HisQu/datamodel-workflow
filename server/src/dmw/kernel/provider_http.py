"""HTTP to a provider: urllib in a worker thread, as DMW's other outward adapters do.

Redirects are not followed, so a request's `Authorization` header never reaches another
host. Bodies and headers never reach a log line or an error; an error names the provider.
"""

from __future__ import annotations

import asyncio
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final, override

from pydantic import BaseModel, ValidationError

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping
    from email.message import Message
    from http.client import HTTPResponse

_MAXIMUM_RESPONSE_BYTES: Final = 1024 * 1024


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
class ProviderResponse:
    status: int
    body: bytes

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


@final
class ProviderHttp:
    __slots__ = ("_opener", "_provider", "_timeout_seconds")

    def __init__(self, *, provider: str, timeout_seconds: int) -> None:
        self._provider = provider
        self._timeout_seconds = timeout_seconds
        self._opener = urllib.request.build_opener(_NoRedirects())

    async def send(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str],
        body: bytes | None = None,
    ) -> ProviderResponse:
        """Any HTTP status comes back as a response; only no answer at all raises."""
        return await asyncio.to_thread(self._send, method, url, headers, body)

    def _send(
        self, method: str, url: str, headers: Mapping[str, str], body: bytes | None
    ) -> ProviderResponse:
        request = urllib.request.Request(  # noqa: S310 - configured https:// (loopback http in tests)
            url, data=body, method=method, headers=dict(headers)
        )
        try:
            # A refusal's body is read under the same handler as an answer's: either may stall.
            status, answer = self._answer(request)
            with answer:
                return ProviderResponse(status, answer.read(_MAXIMUM_RESPONSE_BYTES))
        except (urllib.error.URLError, OSError) as error:
            cause = error.reason if isinstance(error, urllib.error.URLError) else error
            if isinstance(cause, TimeoutError):
                raise provider_timed_out(self._provider, self._timeout_seconds) from None
            raise provider_unavailable(self._provider) from None

    def _answer(
        self, request: urllib.request.Request
    ) -> tuple[int, HTTPResponse | urllib.error.HTTPError]:
        """The provider's status and answer, its body still unread; a refusal is an answer too."""
        try:
            response: HTTPResponse = self._opener.open(request, timeout=self._timeout_seconds)
        except urllib.error.HTTPError as error:
            return error.code, error
        return response.status, response
