"""Frozen scope and bounded read contracts; text bodies never enter a turn record.

A scope's units are of content (`document`, `segment`, `item`, `term`), resolved by module B,
or `statement`s of module D's accepted instance data (K-9), resolved by D; the descriptor is
the same for both. The bound reference vocabularies are `item`s whose text B gives as the
vocabulary's Turtle (`ReferenceVocabulariesScope`). Derived records are `record`s whose text
is the record's bytes in base64, given again by B from a complete set
(`DerivedRecordsScope`). A whole corpus is `corpus_document`s, each document's stored file
(`CorpusDocumentsScope`)."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from dmw.kernel.reference_texts import CollectionVersionRefText, VersionRefText
from dmw.threads.protocol.values import Sha256Digest

PAGE_UNITS = 128
PAGE_BYTES = 4 * 1024 * 1024
UNIT_BYTES = 1024 * 1024
"""The most a text unit holds, so that it fits a text page as JSON. A `corpus_document` is a
stored file, read only as a file of a file set, alone if larger than a contents page: the
corpus's own limits bound it, not this (Sol r1 P1)."""
# The units' JSON a text page holds, beside the page's own.
TEXT_PAGE_ROOM = PAGE_BYTES - 32


class SourceInputModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class FrozenScope(SourceInputModel):
    format: Literal["dmw-source-scope/1"] = "dmw-source-scope/1"
    scope: JsonValue
    scope_digest: Sha256Digest
    unit_count: Annotated[int, Field(ge=0)]
    content_version: CollectionVersionRefText
    corpus_version: CollectionVersionRefText | None
    rendering_version: Literal[1] = 1


class AcceptedDataScope(SourceInputModel):
    """The `scope` of a frozen accepted dataset: module D's accepted instance data of the
    project, or of one document version (`accepted_instance_data@1`, `@2`), one `statement`
    unit each, whose bodies D gives again at read time."""

    kind: Literal["accepted_instance_data"] = "accepted_instance_data"
    document: VersionRefText | None


class ReferenceVocabulariesScope(SourceInputModel):
    """The `scope` of the bound reference vocabularies (`reference_vocabularies@1`): one
    `item` unit per vocabulary, the artifact version that holds it, whose text module B gives
    again at read time: the vocabulary's Turtle, not the artifact's Markdown."""

    kind: Literal["reference_vocabularies"] = "reference_vocabularies"


class RecordedCandidate(SourceInputModel):
    """An item of `documents_of` and the document version whose record it reads."""

    item: Annotated[str, Field(min_length=1, max_length=2000)]
    document: VersionRefText


class LeftOutCandidate(SourceInputModel):
    item: Annotated[str, Field(min_length=1, max_length=2000)]
    reason: Literal["same_document", "not_in_corpus", "no_document"]
    """`same_document`: the subject's own document; `not_in_corpus`: its document is not in
    the bound corpus version; `no_document`: the item names no document."""


class DerivedRecordsScope(SourceInputModel):
    """The `scope` of frozen derived records (`derived_records@1`): one `record` unit per
    document version, whose bytes module B gives again at read time from the complete set
    named here; `status: "none"` when the corpus version has no complete set, with no unit."""

    kind: Literal["derived_records"] = "derived_records"
    record_kind: str
    status: Literal["complete", "none"]
    identity_digest: str | None
    identity: dict[str, JsonValue] | None
    published_by: str | None
    """The Thread entry whose step published the set."""
    subject: VersionRefText | None
    """The subject's document at the bound corpus version; `None` if it is none of its."""
    candidates: tuple[RecordedCandidate, ...]
    left_out: tuple[LeftOutCandidate, ...]


class CorpusDocumentsScope(SourceInputModel):
    """The `scope` of the bound corpus version as its document files (`corpus_documents@1`,
    F162): one `corpus_document` unit per document version without a record of
    `without_records`, whose stored file module B gives again at read time, named by the
    SHA-256 of its bytes. The tool's SDK reads the `segments` types of each as text units."""

    kind: Literal["corpus_documents"] = "corpus_documents"
    without_records: str | None
    segments: tuple[str, ...] | None


def holds_corpus_documents(scope: JsonValue) -> bool:
    """Whether a frozen scope's `scope` is the bound corpus version's document files."""
    return isinstance(scope, dict) and scope.get("kind") == "corpus_documents"


def holds_records(scope: JsonValue) -> bool:
    """Whether a frozen scope's `scope` is frozen derived records."""
    return isinstance(scope, dict) and scope.get("kind") == "derived_records"


def holds_record_units(value: JsonValue) -> bool:
    """Whether a tool input is frozen derived records with at least one `record` unit."""
    return (
        isinstance(value, dict)
        and value.get("format") == "dmw-source-scope/1"
        and holds_records(value.get("scope"))
        and isinstance(count := value.get("unit_count"), int)
        and count > 0
    )


def holds_reference_vocabularies(scope: JsonValue) -> bool:
    """Whether a frozen scope's `scope` is the bound reference vocabularies."""
    return isinstance(scope, dict) and scope.get("kind") == "reference_vocabularies"


def holds_statements(value: JsonValue) -> bool:
    """Whether a tool input is a frozen accepted dataset, whose units are `statement`s."""
    return (
        isinstance(value, dict)
        and value.get("format") == "dmw-source-scope/1"
        and isinstance(scope := value.get("scope"), dict)
        and scope.get("kind") == "accepted_instance_data"
    )


UnitKind = Literal["document", "segment", "item", "term", "statement", "record", "corpus_document"]


def exceeds_its_unit(kind: UnitKind, size_bytes: int) -> bool:
    """Whether a unit of `kind` is too large to freeze: a text unit over `UNIT_BYTES`."""
    return kind != "corpus_document" and size_bytes > UNIT_BYTES


class FrozenUnit(SourceInputModel):
    unit: str
    kind: UnitKind
    text_sha256: Sha256Digest
    size_bytes: Annotated[int, Field(ge=0)]

    @model_validator(mode="after")
    def _within_its_unit(self) -> Self:
        if exceeds_its_unit(self.kind, self.size_bytes):
            msg = "A text unit holds at most 1 MiB."
            raise ValueError(msg)
        return self


class UnitPage(SourceInputModel):
    scope_digest: Sha256Digest
    unit_count: int
    offset: int
    next_offset: int | None
    units: tuple[FrozenUnit, ...]


class UnitText(SourceInputModel):
    unit: str
    text: str
    text_sha256: Sha256Digest
    source_map: None = None

    def page_bytes(self) -> int:
        """Its bytes in a text page; JSON can expand a control character to six bytes."""
        return len(self.model_dump_json().encode())

    def fits_a_page(self) -> bool:
        """Whether a text page can hold it."""
        return self.page_bytes() <= TEXT_PAGE_ROOM
