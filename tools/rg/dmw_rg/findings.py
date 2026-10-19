"""Findings: what the converter noticed in the source and did not fix.

The converter never repairs the source silently. Each anomaly becomes one finding in
`findings.jsonl`, and the manifest counts them by code. Severity says what happened:

- `error`: source content is not carried as given; the entry, or a part of it, is left out
  or would be segmented differently than the source splits it.
- `warning`: carried as given, but the source is probably damaged, or a segment path
  differs from the source's own numbering.
- `info`: a structural fact worth knowing, carried as given.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Final


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class FindingCode(StrEnum):
    INVALID_ENTRY_STRUCTURE = "invalid_entry_structure"
    """The entry is not an object with a header and subentries as v1 wrote them. Left out."""
    DUPLICATE_KEY = "duplicate_key"
    """The RG ID occurred before, in this or an earlier volume. This occurrence is left out."""
    DUPLICATE_FIELD = "duplicate_field"
    """A field name occurs twice in one object; only the first is read."""
    UNEXPECTED_FIELD = "unexpected_field"
    """A field the converter does not know; its content is not carried."""
    ENTRY_WITHOUT_TEXT = "entry_without_text"
    """Neither a head nor a subentry has text. Left out: DMW documents need text."""
    LINE_BREAK_IN_TEXT = "line_break_in_text"
    """A head or subentry holds a line break, so the segmentation would split it."""
    MISSING_HEAD = "missing_head"
    """The entry has no head text; the document starts with its first subentry."""
    EMPTY_SUBENTRY = "empty_subentry"
    """A subentry has no text; it keeps its line but gets no segment."""
    SEGMENT_PATHS_DIFFER_FROM_SOURCE_NUMBERS = "segment_paths_differ_from_source_numbers"
    """`subentry.N` is not the source's subentry number N for every subentry."""
    SURROUNDING_WHITESPACE = "surrounding_whitespace"
    """A head or subentry starts or ends with whitespace; its segment leaves that out."""
    REPLACEMENT_CHARACTER = "replacement_character"
    """U+FFFD in the text: a character was lost before the source file was written."""
    NO_SUBENTRIES = "no_subentries"
    """The entry has a head only (RG 10 often keeps the whole regest in its head)."""
    NON_STANDARD_KEY = "non_standard_key"
    """The RG ID is not eight digits, such as `10208693_AM_336`."""
    KEY_OUTSIDE_VOLUME_RANGE = "key_outside_volume_range"
    """The RG ID does not start with `1` and the two-digit volume number."""
    KEY_OUT_OF_ORDER = "key_out_of_order"
    """The RG ID's number is not above the previous entry's in the same volume."""


SEVERITY_OF: Final[dict[FindingCode, Severity]] = {
    FindingCode.INVALID_ENTRY_STRUCTURE: Severity.ERROR,
    FindingCode.DUPLICATE_KEY: Severity.ERROR,
    FindingCode.DUPLICATE_FIELD: Severity.ERROR,
    FindingCode.UNEXPECTED_FIELD: Severity.ERROR,
    FindingCode.ENTRY_WITHOUT_TEXT: Severity.ERROR,
    FindingCode.LINE_BREAK_IN_TEXT: Severity.ERROR,
    FindingCode.MISSING_HEAD: Severity.WARNING,
    FindingCode.EMPTY_SUBENTRY: Severity.WARNING,
    FindingCode.SEGMENT_PATHS_DIFFER_FROM_SOURCE_NUMBERS: Severity.WARNING,
    FindingCode.SURROUNDING_WHITESPACE: Severity.WARNING,
    FindingCode.REPLACEMENT_CHARACTER: Severity.WARNING,
    FindingCode.NO_SUBENTRIES: Severity.INFO,
    FindingCode.NON_STANDARD_KEY: Severity.INFO,
    FindingCode.KEY_OUTSIDE_VOLUME_RANGE: Severity.WARNING,
    FindingCode.KEY_OUT_OF_ORDER: Severity.INFO,
}

type FindingDetail = dict[str, str | int | list[str]]


@dataclass(frozen=True, slots=True)
class Finding:
    code: FindingCode
    key: str
    detail: FindingDetail = field(default_factory=dict)

    @property
    def severity(self) -> Severity:
        return SEVERITY_OF[self.code]

    def as_json_value(self, volume: str) -> dict[str, str | FindingDetail]:
        return {
            "code": self.code.value,
            "detail": self.detail,
            "key": self.key,
            "severity": self.severity.value,
            "volume": volume,
        }
