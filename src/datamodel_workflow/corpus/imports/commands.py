"""Frozen import commands; transport fields and durable encodings stay flat."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from datamodel_workflow.core.errors import InvalidRequest

from ..models import valid_request_id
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


def check_import_page_identity(
    operation_id: str,
    request_sha256: str | None,
    after_id: str | None,
    next_after: str | None,
) -> None:
    valid_request_id(operation_id, "operation ID", code="corpus.operation_id")
    if request_sha256 is not None and (
        len(request_sha256) != 64
        or any(character not in "0123456789abcdef" for character in request_sha256)
    ):
        raise InvalidRequest(
            "request SHA-256 must be lowercase hexadecimal",
            code="corpus.import.request_hash",
        )
    for cursor in (after_id, next_after):
        if cursor is not None:
            valid_request_id(
                cursor, "source page cursor", code="corpus.import.page_cursor"
            )
