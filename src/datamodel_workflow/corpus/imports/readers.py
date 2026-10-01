"""Installed source page values and the explicit Mongo reader contract."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal

from .config import MongoConnection
from .inputs import ParsedRecord


@dataclass(frozen=True)
class MongoSourceDescriptor:
    source_id: str
    database: str
    collection: str


@dataclass(frozen=True)
class MongoReadResult:
    # Canonical Extended JSON snapshot of projected Mongo values, not wire bytes.
    raw: bytes
    parsed: tuple[ParsedRecord, ...]
    next_after: str | None
    source: MongoSourceDescriptor


class MongoReadError(RuntimeError):
    def __init__(
        self,
        kind: Literal["unavailable", "timeout", "invalid_source", "limit"],
        message: str,
    ) -> None:
        super().__init__(message)
        self.kind = kind


MongoReader = Callable[[MongoConnection, str | None], Awaitable[MongoReadResult]]
