"""The corpus import input (D-7): one record per document, as JSON Lines or a JSON array.

    {"key": "3/57", "text": "Head text.\\n1. First subentry.", "metadata": {"title": "…"}}

`key` is the document's display name and how re-imports find it again: 1 to 200
characters, no surrounding whitespace, no control characters, unique in one import.
`text` is not empty. `metadata` is optional, string to string, and stored as given.
`segments` is the document's own segment tree, for a corpus that takes its segments from
the input (Q-31); it is checked against the text in `input_segments.py`.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from dmw.content.corpus.input_segments import InputSegment
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.kernel.config import ContentSettings

DOCUMENT_KEY_MAXIMUM_LENGTH: Final = 200
_REPORTED_PROBLEMS_MAXIMUM: Final = 20


class ImportMode(StrEnum):
    REPLACE_ALL = "replace_all"
    """The input is the whole corpus: documents whose key is missing are removed."""
    UPSERT = "upsert"
    """Listed documents are added or updated; all others stay as they are."""


class CorpusImportRecord(BaseModel):
    """One document to import."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    key: str = Field(min_length=1, max_length=DOCUMENT_KEY_MAXIMUM_LENGTH)
    text: str = Field(min_length=1)
    metadata: dict[str, str] = Field(default_factory=dict)
    segments: InputSegment | None = Field(
        default=None,
        description="The document's own segment tree, if its corpus takes segments from the "
        'input ("source": "input"); null or absent if the corpus cuts them by rules.',
    )

    @field_validator("key", mode="after")
    @classmethod
    def _key_is_plain(cls, key: str) -> str:
        if key != key.strip() or any(unicodedata.category(character) == "Cc" for character in key):
            message = "must have no surrounding whitespace and no control characters"
            raise ValueError(message)
        return key


@dataclass(frozen=True, slots=True)
class ImportLimits:
    maximum_import_bytes: int
    maximum_documents_per_import: int
    maximum_document_characters: int

    @classmethod
    def of(cls, content: ContentSettings) -> Self:
        """The limits the `content` settings name."""
        return cls(
            maximum_import_bytes=content.maximum_import_bytes,
            maximum_documents_per_import=content.maximum_documents_per_import,
            maximum_document_characters=content.maximum_document_characters,
        )


def parse_json_lines(content: bytes, limits: ImportLimits) -> list[CorpusImportRecord]:
    """Parse a JSON Lines import. Blank lines are skipped; any bad line fails the whole
    import with `CORPUS_IMPORT_INVALID`, naming the lines."""
    if len(content) > limits.maximum_import_bytes:
        raise _limit_exceeded(setting="maximum_import_bytes", limit=limits.maximum_import_bytes)
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError as error:
        raise DmwError(
            ErrorCode.CORPUS_IMPORT_INVALID,
            "The import is not valid UTF-8.",
            details={"byte_offset": error.start},
        ) from error
    records: list[CorpusImportRecord] = []
    problems: list[JsonValue] = []
    # Only "\n" separates lines: JSON strings may hold other line separators unescaped.
    for line_number, line in enumerate(text.split("\n"), start=1):
        if line.strip() == "":
            continue
        try:
            records.append(CorpusImportRecord.model_validate_json(line.removesuffix("\r")))
        except ValidationError as error:
            problems.append({"line": line_number, "problem": _first_problem(error)})
    if problems:
        raise DmwError(
            ErrorCode.CORPUS_IMPORT_INVALID,
            f"{len(problems)} line(s) of the import are not valid document records.",
            details={"problems": problems[:_REPORTED_PROBLEMS_MAXIMUM]},
        )
    check_import_records(records, limits)
    return records


def check_import_records(records: Sequence[CorpusImportRecord], limits: ImportLimits) -> None:
    """Raise if the records break a limit, or two records share a key."""
    if len(records) > limits.maximum_documents_per_import:
        raise _limit_exceeded(
            setting="maximum_documents_per_import", limit=limits.maximum_documents_per_import
        )
    too_long = [
        record.key for record in records if len(record.text) > limits.maximum_document_characters
    ]
    if too_long:
        raise _limit_exceeded(
            setting="maximum_document_characters",
            limit=limits.maximum_document_characters,
            keys=too_long,
        )
    seen_keys: set[str] = set()
    duplicate_keys: list[str] = []
    for record in records:
        if record.key in seen_keys:
            duplicate_keys.append(record.key)
        seen_keys.add(record.key)
    if duplicate_keys:
        reported_keys: list[JsonValue] = list(duplicate_keys[:_REPORTED_PROBLEMS_MAXIMUM])
        raise DmwError(
            ErrorCode.CORPUS_IMPORT_INVALID,
            f"{len(duplicate_keys)} document key(s) occur more than once in the import.",
            details={"duplicate_keys": reported_keys},
        )


def _limit_exceeded(*, setting: str, limit: int, keys: Sequence[str] = ()) -> DmwError:
    details: dict[str, JsonValue] = {"setting": f"content.{setting}", "limit": limit}
    if keys:
        details["keys"] = list(keys[:_REPORTED_PROBLEMS_MAXIMUM])
    return DmwError(
        ErrorCode.CONTENT_LIMIT_EXCEEDED,
        f"The import exceeds the limit content.{setting} = {limit}.",
        details=details,
    )


def _first_problem(error: ValidationError) -> str:
    problem = error.errors(include_input=False, include_url=False)[0]
    location = ".".join(str(part) for part in problem["loc"])
    return f"{location}: {problem['msg']}" if location else str(problem["msg"])
