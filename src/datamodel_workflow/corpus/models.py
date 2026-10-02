"""Pure identities and immutable source payloads for corpus revisions."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import ClassVar

from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.core.errors import InvalidRequest


def utc_timestamp(value: datetime) -> datetime:
    """Mongo's offsetless stored datetimes represent UTC, never browser local time."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def is_valid_id(value: object, *, maximum: int = 200) -> bool:
    """Recognize bounded UTF-8 identities without changing the boundary error type."""
    if (
        not isinstance(value, str)
        or not value
        or value != value.strip()
        or len(value) > maximum
        or "\x00" in value
    ):
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def valid_id(value: str, label: str, *, maximum: int = 200) -> str:
    """Pure identity parser for model validators and decoded input."""
    if not is_valid_id(value, maximum=maximum):
        raise ValueError(
            f"{label} must be nonempty, valid UTF-8 and at most {maximum} characters"
        )
    return value


def valid_request_id(value: str, label: str, *, code: str, maximum: int = 200) -> str:
    """Reject a command identity using the owning boundary's rule code."""
    if not is_valid_id(value, maximum=maximum):
        raise InvalidRequest(
            f"{label} must be nonempty, valid UTF-8 and at most {maximum} characters.",
            code=code,
        )
    return value


@dataclass(frozen=True)
class CorpusScope:
    project_id: str
    corpus_id: str

    def __post_init__(self) -> None:
        valid_request_id(self.project_id, "project ID", code="corpus.scope.project_id")
        valid_request_id(self.corpus_id, "corpus ID", code="corpus.scope.corpus_id")


@dataclass(frozen=True, kw_only=True)
class RevisionCandidate:
    """Exact source content and provenance submitted for an inert revision."""

    document_id: str
    sections: Sequence[str]
    revision: str
    parent: DocumentRef | None
    author_id: str
    reason: str
    origin: str
    fingerprint: str


@dataclass(frozen=True, kw_only=True)
class SourceRevisionSummary:
    document: DocumentRef
    parent: DocumentRef | None
    author_id: str
    reason: str
    created_at: datetime
    sequence: int
    origin: str = "manual"


@dataclass(frozen=True)
class SourceRevision:
    document: DocumentRef
    sections: tuple[str, ...]
    parent: DocumentRef | None
    author_id: str
    reason: str
    created_at: datetime
    origin: str = "manual"

    @property
    def text(self) -> str:
        return "\n".join(self.sections)


class SourceConflict(RuntimeError):
    def __init__(
        self,
        message: str,
        current: DocumentRef | None,
        candidate: DocumentRef | None = None,
    ) -> None:
        super().__init__(message)
        self.current = current
        self.candidate = candidate


class CorpusReadAccessDenied(RuntimeError):
    """The current installation no longer permits this owner to read run sources."""

    code: ClassVar[str] = "corpus_read_denied"


class CorpusUnavailable(RuntimeError):
    """The installed Mongo server cannot provide atomic corpus publication."""
