"""Version references: versioned content at one exact version (NFR-16, architecture §7).

References are the only way one record links to versioned content. Following one always
gives the exact version it pointed to when the link was made. Three kinds, each with one
canonical text form, so text equality is reference equality:

- `VersionRef`, one item version: `<item id>@<blob id>`, for example
  `0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a@3b18e512dba79e4c8300dd08aeb37f8e728b8dad`.
  The version is the Git blob ID of the item's file, the hash of its exact bytes, so equal
  content has an equal reference in every collection version.
- `SegmentRef`, one segment of a document version: `<item id>@<blob id>#<segment path>`,
  for example `…@3b18…8dad#subentry.2`.
- `CollectionVersionRef`, a whole collection (a corpus, or a project's content) at one
  commit: `<collection id>@<commit id>`.
- `ThreadEntryRef`, a Thread version: `<thread id>#<entry number>`. A Thread's log only
  grows, so the path up to one entry never changes (threads.md, Concepts).
- `ResultKey`, a recorded result: its entry's form, with `/r<n>` for a carried revision.
- `StatementRef`, one statement of an instance-data result: `<result key>/statements/<number>`.

Content versions are Git object IDs, because project content lives in Git repositories
(ADR-0003). Why items name blobs and collections name commits: `docs/components/content.md`
D-2.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Self, override

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ItemId, ThreadId

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.kernel.ids import TypedIdentifier

VERSION_SEPARATOR: Final = "@"
SEGMENT_SEPARATOR: Final = "#"
SEGMENT_STEP_SEPARATOR: Final = "/"
SEGMENT_ORDINAL_SEPARATOR: Final = "."

GIT_OBJECT_ID_FORM: Final = r"(?:[0-9a-f]{64}|[0-9a-f]{40})"
"""SHA-256 (64 hex characters) or SHA-1 (40) object IDs, lowercase, as a regular expression."""
_GIT_OBJECT_ID_PATTERN: Final = re.compile(GIT_OBJECT_ID_FORM)

_SEGMENT_REFERENCE_FORM: Final = "<item id>@<blob id>#<segment path>"
_SEGMENT_STEP_FORM: Final = "<segment type>[.<ordinal>]"

_SEGMENT_TYPE_PATTERN: Final = re.compile(r"[a-z][a-z0-9_]{0,62}")
_SEGMENT_STEP_PATTERN: Final = re.compile(
    r"(?P<segment_type>[a-z][a-z0-9_]{0,62})(?:\.(?P<ordinal>[1-9][0-9]{0,8}))?"
)
MAXIMUM_SEGMENT_ORDINAL: Final = 999_999_999
_ENTRY_NUMBER_PATTERN: Final = re.compile(r"[1-9][0-9]{0,17}")
_THREAD_ENTRY_REFERENCE_FORM: Final = "<thread id>#<entry number>"
MAXIMUM_SEGMENT_PATH_STEPS: Final = 32


@dataclass(frozen=True, slots=True)
class _IdentifierAtObjectIdForm:
    """How one kind of `<identifier>@<object id>` reference is named in error messages."""

    reference_kind: str
    expected_form: str
    identifier_label: str
    identifier_part: str
    object_id_part: str


_VERSION_REFERENCE: Final = _IdentifierAtObjectIdForm(
    reference_kind="version reference",
    expected_form="<item id>@<git object id>",
    identifier_label="item ID",
    identifier_part="item_id",
    object_id_part="version",
)
_COLLECTION_VERSION_REFERENCE: Final = _IdentifierAtObjectIdForm(
    reference_kind="collection version reference",
    expected_form="<collection id>@<commit id>",
    identifier_label="collection ID",
    identifier_part="collection_id",
    object_id_part="commit",
)


@dataclass(frozen=True, slots=True)
class GitObjectId:
    """A Git object ID (commit or blob) in lowercase hexadecimal.

    The all-zero ID is rejected: Git uses it for "no object", and a reference must name one.
    """

    hexadecimal: str

    def __post_init__(self) -> None:
        if _GIT_OBJECT_ID_PATTERN.fullmatch(self.hexadecimal) is None:
            _, separator, object_id = self.hexadecimal.rpartition(VERSION_SEPARATOR)
            hint = (
                f" This is a version reference; its Git object ID is the part after "
                f"'{VERSION_SEPARATOR}': {object_id}."
                if separator and _GIT_OBJECT_ID_PATTERN.fullmatch(object_id) is not None
                else ""
            )
            raise DmwError(
                ErrorCode.INVALID_VERSION_REFERENCE,
                "A Git object ID must be 40 or 64 lowercase hexadecimal characters." + hint,
            )
        if self.hexadecimal.strip("0") == "":
            raise DmwError(
                ErrorCode.INVALID_VERSION_REFERENCE,
                "The all-zero Git object ID names no object.",
            )

    @classmethod
    def parse(cls, text: str) -> Self:
        return cls(text)

    @override
    def __str__(self) -> str:
        return self.hexadecimal


@dataclass(frozen=True, slots=True)
class VersionRef:
    """An item at one exact version: the blob of its file. Immutable and hashable."""

    item_id: ItemId
    version: GitObjectId

    @classmethod
    def parse(cls, text: str) -> Self:
        """Parse the canonical form `<item id>@<git object id>`; anything else is rejected."""
        item_id, version = _parse_identifier_at_object_id(text, ItemId, _VERSION_REFERENCE)
        return cls(item_id=item_id, version=version)

    @override
    def __str__(self) -> str:
        return f"{self.item_id}{VERSION_SEPARATOR}{self.version}"


_VERSION_REFERENCE_IN_TEXT: Final = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
    rf"{VERSION_SEPARATOR}{GIT_OBJECT_ID_FORM}(?![0-9a-f])"
)


def version_references_in(text: str) -> Iterator[VersionRef]:
    """Each version reference written somewhere in `text`, such as a recorded payload, in
    order. A text that only has the shape of one (no UUIDv7, the all-zero ID) is skipped."""
    for match in _VERSION_REFERENCE_IN_TEXT.finditer(text):
        try:
            yield VersionRef.parse(match.group(0))
        except DmwError:
            continue


@dataclass(frozen=True, slots=True)
class CollectionVersionRef:
    """A whole collection (one Git repository) at one exact commit."""

    collection_id: CollectionId
    commit: GitObjectId

    @classmethod
    def parse(cls, text: str) -> Self:
        """Parse the canonical form `<collection id>@<commit id>`; anything else is rejected."""
        collection_id, commit = _parse_identifier_at_object_id(
            text, CollectionId, _COLLECTION_VERSION_REFERENCE
        )
        return cls(collection_id=collection_id, commit=commit)

    @override
    def __str__(self) -> str:
        return f"{self.collection_id}{VERSION_SEPARATOR}{self.commit}"


@dataclass(frozen=True, slots=True)
class SegmentStep:
    """One step of a segment path: a segment type, and its ordinal if the type repeats."""

    segment_type: str
    ordinal: int | None

    def __post_init__(self) -> None:
        if _SEGMENT_TYPE_PATTERN.fullmatch(self.segment_type) is None:
            raise DmwError(
                ErrorCode.INVALID_VERSION_REFERENCE,
                "A segment type is 1 to 63 characters: a lowercase letter, then lowercase "
                "letters, digits or underscores.",
                details={"invalid_part": "segment_path"},
            )
        if self.ordinal is not None and not 1 <= self.ordinal <= MAXIMUM_SEGMENT_ORDINAL:
            raise DmwError(
                ErrorCode.INVALID_VERSION_REFERENCE,
                f"A segment ordinal counts from 1 to {MAXIMUM_SEGMENT_ORDINAL}.",
                details={"invalid_part": "segment_path"},
            )

    @override
    def __str__(self) -> str:
        if self.ordinal is None:
            return self.segment_type
        return f"{self.segment_type}{SEGMENT_ORDINAL_SEPARATOR}{self.ordinal}"


@dataclass(frozen=True, slots=True)
class SegmentPath:
    """Where a segment sits in its document, from the document down: `subentry.2/sentence.1`.

    The document itself is not a step. A step without an ordinal names a segment type that
    occurs once in its parent; repeated types count from 1.
    """

    steps: tuple[SegmentStep, ...]

    def __post_init__(self) -> None:
        if not 1 <= len(self.steps) <= MAXIMUM_SEGMENT_PATH_STEPS:
            raise DmwError(
                ErrorCode.INVALID_VERSION_REFERENCE,
                f"A segment path has 1 to {MAXIMUM_SEGMENT_PATH_STEPS} steps.",
                details={"invalid_part": "segment_path"},
            )

    @classmethod
    def parse(cls, text: str) -> Self:
        steps: list[SegmentStep] = []
        for step_text in text.split(SEGMENT_STEP_SEPARATOR):
            match = _SEGMENT_STEP_PATTERN.fullmatch(step_text)
            if match is None:
                raise DmwError(
                    ErrorCode.INVALID_VERSION_REFERENCE,
                    "Each step of a segment path is '<segment type>' or "
                    "'<segment type>.<ordinal>', with the ordinal counting from 1.",
                    details={"invalid_part": "segment_path", "expected_form": _SEGMENT_STEP_FORM},
                )
            ordinal_text = match.group("ordinal")
            steps.append(
                SegmentStep(
                    segment_type=match.group("segment_type"),
                    ordinal=int(ordinal_text) if ordinal_text is not None else None,
                )
            )
        return cls(tuple(steps))

    @override
    def __str__(self) -> str:
        return SEGMENT_STEP_SEPARATOR.join(str(step) for step in self.steps)


@dataclass(frozen=True, slots=True)
class SegmentRef:
    """One segment of one exact document version."""

    document: VersionRef
    segment_path: SegmentPath

    @classmethod
    def parse(cls, text: str) -> Self:
        """Parse `<item id>@<blob id>#<segment path>`; anything else is rejected."""
        document_text, separator, path_text = text.partition(SEGMENT_SEPARATOR)
        if separator == "":
            raise DmwError(
                ErrorCode.INVALID_VERSION_REFERENCE,
                f"A segment reference must have the form '{_SEGMENT_REFERENCE_FORM}'.",
                details={"expected_form": _SEGMENT_REFERENCE_FORM},
            )
        return cls(
            document=VersionRef.parse(document_text), segment_path=SegmentPath.parse(path_text)
        )

    @override
    def __str__(self) -> str:
        return f"{self.document}{SEGMENT_SEPARATOR}{self.segment_path}"


@dataclass(frozen=True, slots=True)
class ThreadEntryRef:
    """One entry of a Thread's log, and so the Thread version up to it. Numbers count from 1."""

    thread_id: ThreadId
    entry_number: int

    def __post_init__(self) -> None:
        if self.entry_number < 1:
            raise DmwError(
                ErrorCode.INVALID_VERSION_REFERENCE,
                "A Thread entry number counts from 1.",
                details={"invalid_part": "entry_number"},
            )

    @classmethod
    def parse(cls, text: str) -> Self:
        """Parse the canonical form `<thread id>#<entry number>`; anything else is rejected."""
        thread_text, separator, number_text = text.partition(SEGMENT_SEPARATOR)
        if separator == "" or _ENTRY_NUMBER_PATTERN.fullmatch(number_text) is None:
            raise DmwError(
                ErrorCode.INVALID_VERSION_REFERENCE,
                f"A Thread entry reference must have the form '{_THREAD_ENTRY_REFERENCE_FORM}', "
                "with the number counting from 1.",
                details={"expected_form": _THREAD_ENTRY_REFERENCE_FORM},
            )
        try:
            thread_id = ThreadId.parse(thread_text)
        except DmwError as error:
            raise DmwError(
                ErrorCode.INVALID_VERSION_REFERENCE,
                f"The Thread ID of a Thread entry reference is invalid: {error.message}",
                details={
                    "expected_form": _THREAD_ENTRY_REFERENCE_FORM,
                    "invalid_part": "thread_id",
                },
                cause=error,
            ) from error
        return cls(thread_id=thread_id, entry_number=int(number_text))

    @classmethod
    def parse_on(cls, text: str, thread_id: ThreadId) -> Self:
        """`#<entry number>`, entry N on `thread_id`'s path, or the canonical form."""
        if text.startswith(SEGMENT_SEPARATOR):
            return cls.parse(f"{thread_id}{text}")
        return cls.parse(text)

    @override
    def __str__(self) -> str:
        return f"{self.thread_id}{SEGMENT_SEPARATOR}{self.entry_number}"


@dataclass(frozen=True, slots=True)
class ResultKey:
    """A recorded result, curated as knowledge data: the Thread entry that made it, and the
    revision a curator carried it forward as, if any. Its text form is the entry's,
    `<thread id>#<entry number>`, with `/r<n>` for revision n. Module D records results by
    it; a step input takes one by it (`dmwp:ResultReference`)."""

    thread_id: ThreadId
    entry_number: int
    revision: int = 0

    def __post_init__(self) -> None:
        ThreadEntryRef(self.thread_id, self.entry_number)
        if self.revision < 0:
            raise DmwError(ErrorCode.INVALID_VALUE, "A revision is nonnegative.")

    @classmethod
    def parse(cls, text: str) -> Self:
        entry, separator, revision = text.partition(_REVISION_SEPARATOR)
        source = ThreadEntryRef.parse(entry)
        if separator and (
            not revision.isdecimal() or str(int(revision)) != revision or int(revision) < 1
        ):
            raise DmwError(ErrorCode.INVALID_VALUE, "A revision counts from 1.")
        return cls(source.thread_id, source.entry_number, int(revision) if separator else 0)

    @override
    def __str__(self) -> str:
        entry = str(ThreadEntryRef(self.thread_id, self.entry_number))
        return f"{entry}{_REVISION_SEPARATOR}{self.revision}" if self.revision else entry


_REVISION_SEPARATOR: Final = "/r"
STATEMENTS_SEPARATOR: Final = "/statements/"


@dataclass(frozen=True, slots=True)
class StatementRef:
    """One statement of an instance-data result, by its number in the whole result. Module D
    serves accepted statements by it; a modelling issue's occurrence names one by it."""

    result: ResultKey
    number: int

    def __post_init__(self) -> None:
        if self.number < 1:
            raise DmwError(ErrorCode.INVALID_VALUE, "A statement counts from 1.")

    @classmethod
    def parse(cls, text: str) -> Self:
        result, separator, number = text.rpartition(STATEMENTS_SEPARATOR)
        if not separator or not number.isdecimal() or str(int(number)) != number:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A statement reference has the form '<result>/statements/<number>'.",
            )
        return cls(ResultKey.parse(result), int(number))

    @override
    def __str__(self) -> str:
        return f"{self.result}{STATEMENTS_SEPARATOR}{self.number}"


def _parse_identifier_at_object_id[IdentifierT: TypedIdentifier](
    text: str, identifier_type: type[IdentifierT], form: _IdentifierAtObjectIdForm
) -> tuple[IdentifierT, GitObjectId]:
    identifier_text, separator, object_id_text = text.partition(VERSION_SEPARATOR)
    if separator == "" or VERSION_SEPARATOR in object_id_text:
        raise DmwError(
            ErrorCode.INVALID_VERSION_REFERENCE,
            f"A {form.reference_kind} must have the form '{form.expected_form}' "
            f"with exactly one '{VERSION_SEPARATOR}'.",
            details={"expected_form": form.expected_form},
        )
    try:
        identifier = identifier_type.parse(identifier_text)
    except DmwError as error:
        raise DmwError(
            ErrorCode.INVALID_VERSION_REFERENCE,
            f"The {form.identifier_label} of a {form.reference_kind} is invalid: {error.message}",
            details={"expected_form": form.expected_form, "invalid_part": form.identifier_part},
            cause=error,
        ) from error
    try:
        object_id = GitObjectId.parse(object_id_text)
    except DmwError as error:
        raise DmwError(
            ErrorCode.INVALID_VERSION_REFERENCE,
            f"The {form.object_id_part} of a {form.reference_kind} is invalid: {error.message}",
            details={"expected_form": form.expected_form, "invalid_part": form.object_id_part},
            cause=error,
        ) from error
    return identifier, object_id
