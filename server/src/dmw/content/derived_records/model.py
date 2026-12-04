"""Derived records: derived data a tool made for each document version of a corpus, kept
by the server as opaque bytes (vector-search.md V-5; workflow design 0.4, "Embed the corpus").

A record belongs to one document version and one *identity*: what a tool says made it (for
example an embedding tool's encoder and preprocessing), named by the record kind and the
digest of that identity. The server never reads a record's bytes. It keeps them, says which
document versions have one, marks a corpus version's set complete when every document has
one, and hands exact records back to a later tool run by digest. Records are regenerable, so
they stay out of the project checkpoint (ADR-0042).

Built provisionally, awaiting acceptance: the stored form is a store format, Johannes's.
"""

from __future__ import annotations

import base64
import hashlib
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import jcs_digest, jcs_text

if TYPE_CHECKING:
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.kernel.refs import CollectionVersionRef, VersionRef

RECORD_KIND_PATTERN: Final = re.compile(r"^[a-z][a-z0-9_-]{0,62}/[1-9][0-9]{0,5}$")
"""A record kind names its format and version, such as `corpus-vectors/1`."""

MAXIMUM_RECORD_BYTES: Final = 768 * 1024
"""A record's bytes; its base64 text then fits one frozen unit of a tool input (1 MiB)."""

MAXIMUM_IDENTITY_CHARACTERS: Final = 4000
"""The identity's canonical JSON: a few names, versions and digests, never data."""


@dataclass(frozen=True, slots=True)
class RecordIdentity:
    """What made a set of records, as the tool that made them states it."""

    kind: str
    identity: dict[str, JsonValue]

    def __post_init__(self) -> None:
        if not RECORD_KIND_PATTERN.fullmatch(self.kind):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A record kind is a lowercase name and a version, such as `corpus-vectors/1`.",
                details={"kind": self.kind[:80]},
            )
        if not self.identity or len(jcs_text(self.identity)) > MAXIMUM_IDENTITY_CHARACTERS:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"A record identity is a non-empty object of at most "
                f"{MAXIMUM_IDENTITY_CHARACTERS} characters as canonical JSON.",
            )

    @property
    def digest(self) -> str:
        """The digest of the identity's canonical JSON: two equal identities share records."""
        return jcs_digest(self.identity)


@dataclass(frozen=True, slots=True)
class DerivedRecord:
    """One record: the bytes a tool made for one document version."""

    document: VersionRef
    data: bytes

    def __post_init__(self) -> None:
        if not self.data or len(self.data) > MAXIMUM_RECORD_BYTES:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                f"A derived record holds 1 to {MAXIMUM_RECORD_BYTES} bytes.",
                details={"document": str(self.document), "size_bytes": len(self.data)},
            )

    def text(self) -> str:
        """The record as a tool reads it: base64 of its bytes."""
        return base64.b64encode(self.data).decode("ascii")


def record_key(kind: str, identity_digest: str, document: VersionRef) -> str:
    """The one key of a record: kind, identity and document version."""
    text = f"{kind}\n{identity_digest}\n{document}"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class RecordSet:
    """A complete set: every document of one corpus version has a record of this identity."""

    corpus_version: CollectionVersionRef
    kind: str
    identity_digest: str
    identity: dict[str, JsonValue]
    document_count: int
    published_by: str
    """The Thread entry whose step published it."""
    published_at: datetime


class PublishOutcome(StrEnum):
    PUBLISHED = "published"
    INCOMPLETE = "incomplete"


@dataclass(frozen=True, slots=True)
class PublishResult:
    outcome: PublishOutcome
    document_count: int
    """The corpus version's documents."""
    missing_count: int
    """Those without a record of the identity; 0 when published."""
    record_set: RecordSet | None
