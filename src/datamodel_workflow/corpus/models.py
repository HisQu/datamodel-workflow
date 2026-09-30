"""Pure identities and immutable source payloads for corpus revisions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from ..text_references import DocumentRef
from ..errors import InvalidRequest


def utc_timestamp(value: datetime) -> datetime:
    """Mongo's offsetless stored datetimes represent UTC, never browser local time."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def valid_id(value: str, label: str, *, maximum: int = 200) -> str:
    if (not isinstance(value, str) or not value or value != value.strip()
            or len(value) > maximum or "\x00" in value):
        raise ValueError(f"{label} must be a nonempty, unpadded string of at most {maximum} characters")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(f"{label} must be valid UTF-8") from error
    return value


def valid_request_id(value: str, label: str, *, maximum: int = 200) -> str:
    """Command guards use domain errors; model validators keep ValueError."""
    try:
        return valid_id(value, label, maximum=maximum)
    except ValueError:
        raise InvalidRequest(f"{label} must be nonempty, valid UTF-8 and at most {maximum} characters.") from None


@dataclass(frozen=True)
class CorpusScope:
    project_id: str
    corpus_id: str

    def __post_init__(self) -> None:
        valid_id(self.project_id, "project ID")
        valid_id(self.corpus_id, "corpus ID")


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
    def __init__(self, message: str, current: DocumentRef | None,
                 candidate: DocumentRef | None = None) -> None:
        super().__init__(message)
        self.current = current
        self.candidate = candidate


class CorpusReadAccessDenied(RuntimeError):
    """The current installation no longer permits this owner to read run sources."""
