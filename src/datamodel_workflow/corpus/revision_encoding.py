"""Revision identity, validated text and opaque corpus cursors."""

from __future__ import annotations

from datamodel_workflow.core.errors import InvalidRequest, stored_data_errors

import base64
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.core.text_references import DocumentRef, require_document_text
from .models import (
    CorpusScope,
    SourceRevision,
    SourceRevisionSummary,
    utc_timestamp,
    valid_id,
)

Row = dict[str, Any]
MAX_LISTING_CURSOR = 2048


def scope_key(scope: CorpusScope) -> str:
    return json_sha256((scope.project_id, scope.corpus_id))


def corpus_timestamp() -> datetime:
    """Capture UTC at Mongo's millisecond precision for stable revision receipts."""
    now = datetime.now(UTC)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


def corpus_identity_sha256(parts: Sequence[Any]) -> str:
    """Hash ordered corpus identity facts with their established UTF-8 JSON bytes."""
    return utf8_sha256(json.dumps(parts, ensure_ascii=False, separators=(",", ":")))


def head_storage_key(scope: CorpusScope, document_id: str) -> str:
    """Bind a current-head storage key to one corpus document."""
    return corpus_identity_sha256((scope.project_id, scope.corpus_id, document_id))


def revision_storage_key(scope: CorpusScope, document_id: str, revision: str) -> str:
    """Bind an immutable revision storage key to one corpus document."""
    return corpus_identity_sha256(
        (scope.project_id, scope.corpus_id, document_id, revision)
    )


def operation_revision(scope: CorpusScope, document_id: str, operation_id: str) -> str:
    """Identify the immutable source revision written by one save operation."""
    return "edit-" + corpus_identity_sha256(
        (scope.project_id, scope.corpus_id, document_id, operation_id)
    )


def validate_source_sections(
    sections: Sequence[str], maximum_sections: int, maximum_characters: int
) -> tuple[str, ...]:
    if isinstance(sections, (str, bytes)) or not isinstance(sections, Sequence):
        raise InvalidRequest(
            "sections must be a sequence of strings", code="corpus.source.section_type"
        )
    parts = tuple(sections)
    if any(not isinstance(part, str) for part in parts):
        raise InvalidRequest(
            "sections must contain strings", code="corpus.source.section_type"
        )
    if not 1 <= len(parts) <= maximum_sections:
        raise InvalidRequest(
            f"source requires 1 to {maximum_sections} text sections",
            code="corpus.source.section_limit",
        )
    text = "\n".join(parts)
    if not text or len(text) > maximum_characters:
        raise InvalidRequest(
            f"source text requires 1 to {maximum_characters} characters",
            code="corpus.source.text_limit",
        )
    try:
        text.encode("utf-8")
    except UnicodeEncodeError as error:
        raise InvalidRequest(
            "source text must be valid UTF-8", code="corpus.source.text_encoding"
        ) from error
    return parts


def source_revision_from_row(row: Row) -> SourceRevision:
    """Decode recorded provenance and verify the exact stored source text."""
    with stored_data_errors():
        created = utc_timestamp(row["created_at"])
        document = DocumentRef.model_validate(row["document"])
        sections = tuple(row["sections"])
        require_document_text(document, "\n".join(sections))
        return SourceRevision(
            document=document,
            sections=sections,
            parent=DocumentRef.model_validate(row["parent"]) if row["parent"] else None,
            author_id=row["author_id"],
            reason=row["reason"],
            created_at=created,
            origin=row["origin"],
        )


def source_summary_from_row(row: Row) -> SourceRevisionSummary:
    """Decode the history projection without fetching its source text."""
    with stored_data_errors():
        created = utc_timestamp(row["created_at"])
        return SourceRevisionSummary(
            document=DocumentRef.model_validate(row["document"]),
            parent=DocumentRef.model_validate(row["parent"]) if row["parent"] else None,
            author_id=row["author_id"],
            reason=row["reason"],
            created_at=created,
            origin=row["origin"],
            sequence=row["sequence"],
        )


def history_cursor(summary: SourceRevisionSummary) -> str:
    """Stable cursor for history's per-document commit sequence."""
    scope = CorpusScope(summary.document.project_id, summary.document.corpus_id)
    key = revision_storage_key(
        scope, summary.document.document_id, summary.document.revision
    )
    value = json.dumps((summary.sequence, key), separators=(",", ":"))
    return base64.urlsafe_b64encode(value.encode("ascii")).decode("ascii").rstrip("=")


def decode_source_history_cursor(value: str) -> tuple[int, str]:
    if not isinstance(value, str) or not 1 <= len(value) <= 512:
        raise InvalidRequest("invalid history cursor", code="corpus.history.cursor")
    try:
        decoded = base64.b64decode(
            value + "=" * (-len(value) % 4), altchars=b"-_", validate=True
        )
        sequence, key = json.loads(decoded)
        if (
            type(sequence) is not int
            or sequence < 1
            or not isinstance(key, str)
            or len(key) != 64
        ):
            raise ValueError
        int(key, 16)
        return sequence, key
    except (ValueError, TypeError, UnicodeError) as error:
        raise InvalidRequest(
            "invalid history cursor", code="corpus.history.cursor"
        ) from error


def encode_source_listing_cursor(
    scope: CorpusScope, version: int, document_id: str, query: str = ""
) -> str:
    parts = (scope_key(scope), version, document_id)
    value = json.dumps(
        (*parts, query) if query else parts, ensure_ascii=False, separators=(",", ":")
    )
    return base64.urlsafe_b64encode(value.encode("utf-8")).decode("ascii").rstrip("=")


def decode_source_listing_cursor(
    value: str, scope: CorpusScope, query: str = ""
) -> tuple[int, str]:
    if not isinstance(value, str) or not 1 <= len(value) <= MAX_LISTING_CURSOR:
        raise InvalidRequest(
            "invalid source listing cursor", code="corpus.source.cursor"
        )
    try:
        raw = base64.b64decode(
            value + "=" * (-len(value) % 4), altchars=b"-_", validate=True
        )
        parts = json.loads(raw.decode("utf-8"))
        if not isinstance(parts, list) or len(parts) not in (3, 4):
            raise ValueError
        encoded_scope, version, document_id = parts[:3]
        cursor_query = parts[3] if len(parts) == 4 else ""
        if (
            encoded_scope != scope_key(scope)
            or type(version) is not int
            or version < 0
            or cursor_query != query
        ):
            raise ValueError
        valid_id(document_id, "document ID")
        if encode_source_listing_cursor(scope, version, document_id, query) != value:
            raise ValueError
        return version, document_id
    except (ValueError, TypeError, UnicodeError) as error:
        raise InvalidRequest(
            "invalid source listing cursor", code="corpus.source.cursor"
        ) from error


def import_source_key(scope: CorpusScope, source: Row) -> str:
    """Identify one external source within the installed corpus."""
    return corpus_identity_sha256(
        (
            scope.project_id,
            scope.corpus_id,
            source["kind"],
            source["connection_id"],
            source["locator"],
        )
    )


def import_operation_key(scope: CorpusScope, owner_id: str, operation_id: str) -> str:
    """Identify one owner's idempotent capture or scan operation."""
    return corpus_identity_sha256(
        (scope.project_id, scope.corpus_id, owner_id, operation_id)
    )
