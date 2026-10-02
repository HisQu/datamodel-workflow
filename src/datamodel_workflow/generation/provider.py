"""Provider transport and token estimation injected by composition."""

from collections.abc import Callable
from typing import Protocol
from datamodel_workflow.core.completion import (
    CompletionRequest,
    CompletionResponse,
    Message,
)

TokenEstimator = Callable[[tuple[Message, ...]], int]


class ProviderRateLimited(Exception):
    """The injected provider refused another call because of a rate limit."""


class CompletionPort(Protocol):
    async def __aexit__(self, *args: object) -> None: ...
    def validate_request(self, request: CompletionRequest) -> None: ...
    async def complete(self, request: CompletionRequest) -> CompletionResponse: ...
    def estimate_tokens(self, messages: tuple[Message, ...]) -> int: ...
