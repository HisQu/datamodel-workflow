"""One RG entry becomes one DMW document, with the segments the source splits it into.

The document text is the head, then each subentry on a line of its own:

    <head>\\n<subentry 1>\\n<subentry 2>

Nothing else is added, so every segment's text is exactly the source's text. The
segmentation configuration (`SEGMENTATION`) splits at each line break: the first line is
the `head`, every further line a `subentry`. The content spec accepts pre-split input
(Q-31), but the server's import format does not carry segments yet, so the split the
source gives is written beside the documents as expected segments, and the dry run
checks that the server's segmenter reproduces it exactly.

Pure: no files, no clock.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw_rg.findings import Finding, FindingCode

if TYPE_CHECKING:
    from dmw_rg.source import RgEntry, RgVolume

LINE_SEPARATOR: Final = "\n"
DOCUMENT_SEGMENT_TYPE: Final = "entry"
HEAD_SEGMENT_TYPE: Final = "head"
SUBENTRY_SEGMENT_TYPE: Final = "subentry"
REPLACEMENT_CHARACTER: Final = "�"

SEGMENTATION: Final = {
    "citation_forms": [
        {"first": 0, "short": "{document}/{segment}"},
        {"first": 0, "short": "{document}-{segment}"},
    ],
    "document_segment_type": DOCUMENT_SEGMENT_TYPE,
    "format": "dmw-segmentation/1",
    "key_forms": [{"key": "1{volume:2}{entry:5}", "short": "{volume}/{entry}"}],
    "rules": {
        DOCUMENT_SEGMENT_TYPE: {
            "boundary_pattern": "\\n",
            "leading_segment_type": HEAD_SEGMENT_TYPE,
            "repeated_segment_type": SUBENTRY_SEGMENT_TYPE,
            "trim_whitespace": True,
        }
    },
    "segment_labels": {
        HEAD_SEGMENT_TYPE: [{"language": "de", "text": "Kopf"}, {"language": "en", "text": "Head"}],
        SUBENTRY_SEGMENT_TYPE: [
            {"language": "de", "text": "Regest"},
            {"language": "en", "text": "Regest"},
        ],
    },
}
"""The `dmw-segmentation/1` configuration that cuts the documents written here (D-6)."""

_STANDARD_KEY_LENGTH: Final = 8


@dataclass(frozen=True, slots=True)
class ExpectedSegment:
    """A child of the `entry` segment as the source splits it: a half-open span in code
    points, as DMW's segments are."""

    segment_type: str
    ordinal: int | None
    start: int
    end: int
    source_number: str | None
    """The subentry's number in the source; `None` for the head."""

    @property
    def path(self) -> str:
        """The segment path DMW gives it, such as `head` or `subentry.2`."""
        return self.segment_type if self.ordinal is None else f"{self.segment_type}.{self.ordinal}"


@dataclass(frozen=True, slots=True)
class RgDocument:
    key: str
    text: str
    metadata: dict[str, str]
    segments: tuple[ExpectedSegment, ...]
    """The children of the whole-document segment, in order."""


@dataclass(frozen=True, slots=True)
class ComposedEntry:
    document: RgDocument | None
    """`None` if the entry cannot be a document; its findings say why."""
    findings: tuple[Finding, ...]


def compose_document(entry: RgEntry, volume: RgVolume) -> ComposedEntry:
    """The document for one entry, and every anomaly noticed in it."""
    key = entry.rg_id
    findings = list(_key_findings(key, volume))
    head = entry.head if entry.head is not None else ""
    parts: list[tuple[str, str | None, str]] = [(HEAD_SEGMENT_TYPE, None, head)]
    parts.extend(
        (SUBENTRY_SEGMENT_TYPE, subentry.number, subentry.text) for subentry in entry.subentries
    )

    segments: list[ExpectedSegment] = []
    text_parts: list[str] = []
    position = 0
    subentry_ordinal = 0
    for segment_type, source_number, part_text in parts:
        if text_parts:
            text_parts.append(LINE_SEPARATOR)
            position += len(LINE_SEPARATOR)
        text_parts.append(part_text)
        where = "head" if source_number is None else f"subentry {source_number}"
        findings.extend(_text_findings(key, part_text, where=where))
        stripped = part_text.strip()
        if stripped:
            ordinal = None
            if segment_type == SUBENTRY_SEGMENT_TYPE:
                subentry_ordinal += 1
                ordinal = subentry_ordinal
            # The segmentation trims surrounding whitespace, so the segment does too.
            start = position + (len(part_text) - len(part_text.lstrip()))
            segments.append(
                ExpectedSegment(segment_type, ordinal, start, start + len(stripped), source_number)
            )
        elif source_number is None:
            findings.append(Finding(FindingCode.MISSING_HEAD, key))
        else:
            findings.append(Finding(FindingCode.EMPTY_SUBENTRY, key, {"number": source_number}))
        position += len(part_text)

    if not entry.subentries:
        findings.append(Finding(FindingCode.NO_SUBENTRIES, key))
    findings.extend(_numbering_findings(key, segments))
    if not segments:
        findings.append(Finding(FindingCode.ENTRY_WITHOUT_TEXT, key))
        return ComposedEntry(document=None, findings=tuple(findings))
    document = RgDocument(
        key=key,
        text="".join(text_parts),
        metadata={"volume": volume.name},
        segments=tuple(segments),
    )
    return ComposedEntry(document=document, findings=tuple(findings))


def _text_findings(key: str, text: str, *, where: str) -> list[Finding]:
    findings: list[Finding] = []
    if LINE_SEPARATOR in text:
        findings.append(Finding(FindingCode.LINE_BREAK_IN_TEXT, key, {"where": where}))
    if text.strip() and text != text.strip():
        findings.append(Finding(FindingCode.SURROUNDING_WHITESPACE, key, {"where": where}))
    if REPLACEMENT_CHARACTER in text:
        detail: dict[str, str | int | list[str]] = {
            "where": where,
            "count": text.count(REPLACEMENT_CHARACTER),
        }
        findings.append(Finding(FindingCode.REPLACEMENT_CHARACTER, key, detail))
    return findings


def _numbering_findings(key: str, segments: list[ExpectedSegment]) -> list[Finding]:
    differing = [
        f"{segment.source_number} -> {segment.path}"
        for segment in segments
        if segment.source_number is not None and segment.source_number != str(segment.ordinal)
    ]
    if not differing:
        return []
    detail: dict[str, str | int | list[str]] = {"source_number_to_segment_path": differing}
    return [Finding(FindingCode.SEGMENT_PATHS_DIFFER_FROM_SOURCE_NUMBERS, key, detail)]


def _key_findings(key: str, volume: RgVolume) -> list[Finding]:
    findings: list[Finding] = []
    if not (len(key) == _STANDARD_KEY_LENGTH and key.isascii() and key.isdigit()):
        findings.append(Finding(FindingCode.NON_STANDARD_KEY, key))
    expected_prefix = f"1{volume.number:02d}"
    if not key.startswith(expected_prefix):
        findings.append(
            Finding(FindingCode.KEY_OUTSIDE_VOLUME_RANGE, key, {"expected_prefix": expected_prefix})
        )
    return findings
