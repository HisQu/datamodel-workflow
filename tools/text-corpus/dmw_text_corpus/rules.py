"""Segmentation rules `dmw-text-segmentation/1`: how files become documents, and documents
become a tree of segments. Data, not code: in DMW they are a reviewed artifact, and the
JSON Schema `segmentation_rules.schema.json` describes them. Pure.

    {"format": "dmw-text-segmentation/1",
     "file_suffixes": [".txt", ".md", ".html", ".docx", ".pdf"],
     "body": {"starts_after": null, "ends_before": null},
     "documents": {"split": "file"},
     "document_segment_type": "document",
     "levels": [
       {"segment_type": "section", "split": "headings", "heading_level": 1,
        "heading_segment_type": "heading", "leading_segment_type": null},
       {"segment_type": "paragraph", "split": "paragraphs"}],
     "sizes": {"small_segment_characters": 3, "large_segment_characters": 20000}}

- `body` cuts boilerplate off every file: the text after the first match of `starts_after`
  and before the first match of `ends_before` after it (Python regular expressions).
- `documents` says how a file becomes documents: one per `file`, or one per Markdown
  heading of a level (`headings`), per page (`pages`), or per match of a `pattern`.
- `levels` cut each document, from the top down. A level that finds no boundary in a span
  is skipped there, so a document without headings goes straight to its paragraphs. The
  same four ways as for documents, with `paragraphs` instead of `file`.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import StrEnum
from importlib.resources import files
from typing import TYPE_CHECKING, Final

from dmw_text_corpus.formats import FORMAT_BY_SUFFIX

if TYPE_CHECKING:
    from collections.abc import Mapping

RULES_FORMAT: Final = "dmw-text-segmentation/1"
SEGMENT_TYPE_PATTERN: Final = re.compile(r"[a-z][a-z0-9_]{0,62}")
"""DMW's segment type names (content D-6)."""
MAXIMUM_LEVELS: Final = 6
"""With the document and a heading child at the bottom, a tree is 8 deep: the server's
default `content.maximum_segment_depth`."""
MAXIMUM_HEADING_LEVEL: Final = 6
SUPPORTED_SUFFIXES: Final = frozenset(FORMAT_BY_SUFFIX)


class RulesError(ValueError):
    """The rules are not `dmw-text-segmentation/1`; the message names the field."""


class SplitKind(StrEnum):
    FILE = "file"
    """Documents only: one document per file."""
    HEADINGS = "headings"
    """At each Markdown heading line of exactly `heading_level` (`## Title` is level 2)."""
    PAGES = "pages"
    """At each page start, for formats with pages (PDF); finds nothing in others."""
    PARAGRAPHS = "paragraphs"
    """Levels only: at each run of non-blank lines."""
    PATTERN = "pattern"
    """At each match of `pattern`, or of its named group `start` if it has one."""


@dataclass(frozen=True, slots=True)
class Split:
    kind: SplitKind
    heading_level: int | None = None
    pattern: re.Pattern[str] | None = None


@dataclass(frozen=True, slots=True)
class DocumentRule:
    split: Split
    heading_segment_type: str | None
    """`headings` only: the heading line becomes the document's first segment of this type;
    `None` leaves it in the document's text without a segment of its own."""
    keep_text_before_first: bool
    """Text before the first boundary becomes a document of its own (`<file>/0`)."""


@dataclass(frozen=True, slots=True)
class SegmentLevel:
    segment_type: str
    split: Split
    heading_segment_type: str | None
    """`headings` only: the heading line becomes the segment's first child of this type."""
    leading_segment_type: str | None
    """Text before the first boundary becomes a segment of this type; with `None`, its own
    segments from the levels below join the parent directly."""


@dataclass(frozen=True, slots=True)
class BodyBounds:
    starts_after: re.Pattern[str] | None
    ends_before: re.Pattern[str] | None


@dataclass(frozen=True, slots=True)
class SizeLimits:
    small_segment_characters: int
    large_segment_characters: int


@dataclass(frozen=True, slots=True)
class SegmentationRules:
    file_suffixes: frozenset[str]
    body: BodyBounds
    documents: DocumentRule
    document_segment_type: str
    levels: tuple[SegmentLevel, ...]
    sizes: SizeLimits


_TOP_KEYS: Final = frozenset(
    {"format", "file_suffixes", "body", "documents", "document_segment_type", "levels", "sizes"}
)
_DOCUMENT_KINDS: Final = (SplitKind.FILE, SplitKind.HEADINGS, SplitKind.PAGES, SplitKind.PATTERN)
_LEVEL_KINDS: Final = (
    SplitKind.HEADINGS,
    SplitKind.PAGES,
    SplitKind.PARAGRAPHS,
    SplitKind.PATTERN,
)


def default_rules_value() -> object:
    """The default rules (`default_rules.json`): Markdown headings of levels 1 to 3, then
    paragraphs, one document per file."""
    return json.loads(files("dmw_text_corpus").joinpath("default_rules.json").read_text("utf-8"))


def rules_from_value(value: object) -> SegmentationRules:
    """The rules in a parsed JSON value; `RulesError` naming the first field that is wrong."""
    top = _object(value, "rules", _TOP_KEYS)
    if top.get("format") != RULES_FORMAT:
        message = f"format: must be {RULES_FORMAT!r}"
        raise RulesError(message)
    suffixes = _string_list(top.get("file_suffixes"), "file_suffixes")
    unsupported = sorted(set(suffixes) - SUPPORTED_SUFFIXES)
    if not suffixes or unsupported:
        raise RulesError(
            f"file_suffixes: name at least one of {sorted(SUPPORTED_SUFFIXES)}"
            + (f"; not {unsupported}" if unsupported else "")
        )
    levels_value = top.get("levels")
    if not isinstance(levels_value, list) or len(levels_value) > MAXIMUM_LEVELS:
        message = f"levels: a list of at most {MAXIMUM_LEVELS} levels"
        raise RulesError(message)
    levels = tuple(_level(entry, f"levels[{index}]") for index, entry in enumerate(levels_value))
    document_segment_type = _segment_type(top.get("document_segment_type"), "document_segment_type")
    level_types = [document_segment_type, *(level.segment_type for level in levels)]
    if len(set(level_types)) != len(level_types):
        message = "levels: every level and the document need a segment type of their own"
        raise RulesError(message)
    return SegmentationRules(
        file_suffixes=frozenset(suffixes),
        body=_body(top.get("body")),
        documents=_documents(top.get("documents")),
        document_segment_type=document_segment_type,
        levels=levels,
        sizes=_sizes(top.get("sizes")),
    )


def _documents(value: object) -> DocumentRule:
    entry = _object(
        value,
        "documents",
        frozenset(
            {"split", "heading_level", "pattern", "heading_segment_type", "keep_text_before_first"}
        ),
    )
    split = _split(entry, "documents", _DOCUMENT_KINDS)
    keep = entry.get("keep_text_before_first", True)
    if not isinstance(keep, bool):
        message = "documents.keep_text_before_first: true or false"
        raise RulesError(message)
    return DocumentRule(
        split=split,
        heading_segment_type=_heading_segment_type(entry, split, "documents"),
        keep_text_before_first=keep,
    )


def _level(value: object, where: str) -> SegmentLevel:
    entry = _object(
        value,
        where,
        frozenset(
            {
                "segment_type",
                "split",
                "heading_level",
                "pattern",
                "heading_segment_type",
                "leading_segment_type",
            }
        ),
    )
    split = _split(entry, where, _LEVEL_KINDS)
    leading = entry.get("leading_segment_type")
    return SegmentLevel(
        segment_type=_segment_type(entry.get("segment_type"), f"{where}.segment_type"),
        split=split,
        heading_segment_type=_heading_segment_type(entry, split, where),
        leading_segment_type=None
        if leading is None
        else _segment_type(leading, f"{where}.leading_segment_type"),
    )


def _split(entry: Mapping[str, object], where: str, kinds: tuple[SplitKind, ...]) -> Split:
    kind_text = entry.get("split")
    kind = next((kind for kind in kinds if kind.value == kind_text), None)
    if kind is None:
        message = f"{where}.split: one of {[kind.value for kind in kinds]}"
        raise RulesError(message)
    heading_level = entry.get("heading_level")
    pattern = entry.get("pattern")
    if kind is SplitKind.HEADINGS:
        if not isinstance(heading_level, int) or not 1 <= heading_level <= MAXIMUM_HEADING_LEVEL:
            message = f"{where}.heading_level: 1 to {MAXIMUM_HEADING_LEVEL} for headings"
            raise RulesError(message)
        return Split(kind, heading_level=heading_level)
    if heading_level is not None:
        message = f"{where}.heading_level: only for headings"
        raise RulesError(message)
    if kind is SplitKind.PATTERN:
        return Split(kind, pattern=_pattern(pattern, f"{where}.pattern"))
    if pattern is not None:
        message = f"{where}.pattern: only for pattern"
        raise RulesError(message)
    return Split(kind)


def _heading_segment_type(entry: Mapping[str, object], split: Split, where: str) -> str | None:
    value = entry.get("heading_segment_type")
    if value is None:
        return None
    if split.kind is not SplitKind.HEADINGS:
        message = f"{where}.heading_segment_type: only for headings"
        raise RulesError(message)
    return _segment_type(value, f"{where}.heading_segment_type")


def _body(value: object) -> BodyBounds:
    entry = _object(value, "body", frozenset({"starts_after", "ends_before"}))
    starts_after = entry.get("starts_after")
    ends_before = entry.get("ends_before")
    return BodyBounds(
        starts_after=None if starts_after is None else _pattern(starts_after, "body.starts_after"),
        ends_before=None if ends_before is None else _pattern(ends_before, "body.ends_before"),
    )


def _sizes(value: object) -> SizeLimits:
    entry = _object(
        value, "sizes", frozenset({"small_segment_characters", "large_segment_characters"})
    )
    small = entry.get("small_segment_characters")
    large = entry.get("large_segment_characters")
    if not isinstance(small, int) or not isinstance(large, int) or not 0 <= small < large:
        message = "sizes: whole numbers, 0 <= small_segment_characters < large_…"
        raise RulesError(message)
    return SizeLimits(small_segment_characters=small, large_segment_characters=large)


def _object(value: object, where: str, keys: frozenset[str]) -> Mapping[str, object]:
    if not isinstance(value, dict):
        message = f"{where}: must be an object"
        raise RulesError(message)
    unknown = sorted(str(key) for key in value if key not in keys)
    if unknown:
        message = f"{where}: unknown fields {unknown}"
        raise RulesError(message)
    return {str(key): entry for key, entry in value.items()}


def _string_list(value: object, where: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(entry, str) for entry in value):
        message = f"{where}: a list of texts"
        raise RulesError(message)
    return [str(entry) for entry in value]


def _segment_type(value: object, where: str) -> str:
    if not isinstance(value, str) or SEGMENT_TYPE_PATTERN.fullmatch(value) is None:
        message = f"{where}: lower case letters, digits and '_', starting with a letter"
        raise RulesError(message)
    return value


def _pattern(value: object, where: str) -> re.Pattern[str]:
    if not isinstance(value, str) or not value:
        message = f"{where}: a regular expression"
        raise RulesError(message)
    try:
        return re.compile(value, re.MULTILINE)
    except re.error as error:
        message = f"{where}: {error}"
        raise RulesError(message) from error
