"""Frozen import commands; transport fields and durable encodings stay flat."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .inputs import ImportRecipe, ParsedImport


@dataclass(frozen=True, kw_only=True)
class ImportPayload:
    """Original bytes, their decoding recipe and the corresponding parsed page."""

    raw: bytes
    recipe: ImportRecipe
    parsed: ParsedImport


@dataclass(frozen=True, kw_only=True)
class ImportCapture:
    """External source attribution captured alongside one observed page."""

    source: dict[str, Any]
    rights: dict[str, Any] | None = None
    retrieved_at: datetime | None = None


@dataclass(frozen=True, kw_only=True)
class ImportPageIdentity:
    """Idempotent capture operation and the connector pagination observation."""

    operation_id: str
    request_sha256: str | None = None
    after_id: str | None = None
    next_after: str | None = None


@dataclass(frozen=True, kw_only=True)
class AbsenceDecisionCommand:
    """One reviewed absent record decision against a specific preview."""

    operation_id: str
    document_id: str
    action: str
    reason: str
    expected_preview_sha256: str
