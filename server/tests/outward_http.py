"""The server's outward HTTP recorded at its one boundary, `ProviderHttp.exchange`: what an
adapter's real entry point sends (time limit, request, whether it reads the body), answered
from a script. Nothing leaves the process. The fixture is `outward_http` in conftest.py."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dmw.kernel.provider_http import NoAnswer, ProviderResponse

if TYPE_CHECKING:
    from dmw.kernel.provider_http import OutwardRequest, ProviderHttp


@dataclass(frozen=True, slots=True)
class SentRequest:
    timeout_seconds: float
    request: OutwardRequest
    read_body: bool


@dataclass(slots=True)
class OutwardHttpRecorder:
    answers: list[ProviderResponse | NoAnswer] = field(default_factory=list)
    """Given in order, one per request; a request beyond them gets 200 with an empty body."""
    sent: list[SentRequest] = field(default_factory=list)

    async def exchange(
        self, http: ProviderHttp, request: OutwardRequest, *, read_body: bool = True
    ) -> ProviderResponse | NoAnswer:
        self.sent.append(SentRequest(http.timeout_seconds, request, read_body))
        return self.answers.pop(0) if self.answers else ProviderResponse(200, b"")
