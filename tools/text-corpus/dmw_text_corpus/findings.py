"""What a conversion found, for the person who checks it before a curator merges the import:
counts, segment sizes per type, and every file or segment that needs a look. Pure."""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw_text_corpus.rules import SegmentationRules
    from dmw_text_corpus.splitting import NumberedSegment

LISTED_MAXIMUM: Final = 30
"""Findings of one code listed by name; the rest are counted."""


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class FindingCode(StrEnum):
    FILE_UNREADABLE = "file_unreadable"
    DOCUMENT_TOO_LONG = "document_too_long"
    """Longer than the server takes (`content.maximum_document_characters`); left out."""
    FILE_WITHOUT_TEXT = "file_without_text"
    """Nothing to import, such as a scanned PDF without a text layer."""
    PAGES_WITHOUT_TEXT = "pages_without_text"
    """Pages that need OCR, which the converter does not do."""
    RULES_DID_NOT_FIT = "rules_did_not_fit"
    SEGMENT_LARGE = "segment_large"
    DOCUMENT_WITHOUT_SEGMENTS = "document_without_segments"
    DUPLICATE_TEXT = "duplicate_text"
    SEGMENT_SMALL = "segment_small"
    READER_NOTE = "reader_note"
    """A guessed encoding, a DOCX style mammoth did not know, and the like."""
    FILE_SKIPPED = "file_skipped"
    """A suffix the rules do not name."""


_CODES: Final = {
    FindingCode.FILE_UNREADABLE: (Severity.ERROR, "Files that could not be read"),
    FindingCode.DOCUMENT_TOO_LONG: (Severity.ERROR, "Documents too long for the server (left out)"),
    FindingCode.FILE_WITHOUT_TEXT: (
        Severity.WARNING,
        "Files without text (scans need OCR; left out)",
    ),
    FindingCode.PAGES_WITHOUT_TEXT: (Severity.WARNING, "PDF pages without a text layer (need OCR)"),
    FindingCode.RULES_DID_NOT_FIT: (Severity.WARNING, "Where the segmentation rules did not fit"),
    FindingCode.SEGMENT_LARGE: (Severity.WARNING, "Very large segments"),
    FindingCode.DOCUMENT_WITHOUT_SEGMENTS: (Severity.WARNING, "Documents no level cut"),
    FindingCode.DUPLICATE_TEXT: (Severity.WARNING, "Documents with the same text as another"),
    FindingCode.SEGMENT_SMALL: (Severity.INFO, "Very small segments"),
    FindingCode.READER_NOTE: (Severity.INFO, "Notes from the readers"),
    FindingCode.FILE_SKIPPED: (Severity.INFO, "Files skipped"),
}
"""Severity and report heading of each code, in the report's order."""


@dataclass(frozen=True, slots=True)
class Finding:
    code: FindingCode
    where: str
    """A file, a document key, or `key#segment path`."""
    detail: str = ""

    @property
    def severity(self) -> Severity:
        return _CODES[self.code][0]


@dataclass(slots=True)
class FileSummary:
    path: str
    format_name: str
    documents: int = 0
    characters: int = 0
    pages: int = 0


@dataclass(slots=True)
class Findings:
    rules: SegmentationRules
    findings: list[Finding] = field(default_factory=list)
    files: list[FileSummary] = field(default_factory=list)
    segment_sizes: defaultdict[str, list[int]] = field(default_factory=lambda: defaultdict(list))
    """Characters of every segment, by segment type."""
    _level_types: frozenset[str] = field(init=False, default=frozenset())

    def __post_init__(self) -> None:
        self._level_types = frozenset(level.segment_type for level in self.rules.levels)

    @property
    def document_count(self) -> int:
        return sum(summary.documents for summary in self.files)

    def add(self, code: FindingCode, where: str, detail: str = "") -> None:
        self.findings.append(Finding(code, where, detail))

    def add_tree(self, key: str, tree: NumberedSegment) -> None:
        """Count the segments of one document and note the very small and very large."""
        if not tree.children:
            self.add(FindingCode.DOCUMENT_WITHOUT_SEGMENTS, key)
        sizes = self.rules.sizes
        for steps, segment in _segments(tree, ()):
            size = segment.end - segment.start
            self.segment_sizes[segment.segment_type].append(size)
            if size > sizes.large_segment_characters and not segment.children:
                self.add(
                    FindingCode.SEGMENT_LARGE, f"{key}#{'/'.join(steps)}", f"{size} characters"
                )
            elif (
                size < sizes.small_segment_characters and segment.segment_type in self._level_types
            ):
                self.add(
                    FindingCode.SEGMENT_SMALL, f"{key}#{'/'.join(steps)}", f"{size} characters"
                )

    def counts_by_severity(self) -> dict[str, int]:
        return dict(sorted(Counter(finding.severity.value for finding in self.findings).items()))

    def report(self, title: str) -> str:
        """Markdown, as the person checking the import reads it in DMW."""
        characters = sum(summary.characters for summary in self.files)
        read = sum(1 for summary in self.files if summary.documents)
        lines = [
            f"## {title}",
            "",
            f"{read} of {len(self.files)} files made {self.document_count} documents, "
            f"{characters} characters of text.",
            "",
            "| Segment type | Segments | Smallest | Median | Largest |",
            "| --- | ---: | ---: | ---: | ---: |",
            *(
                f"| {segment_type} | {len(sizes)} | {min(sizes)} | "
                f"{int(statistics.median(sizes))} | {max(sizes)} |"
                for segment_type, sizes in sorted(self.segment_sizes.items())
            ),
            "",
            "| File | Format | Documents | Characters | Pages |",
            "| --- | --- | ---: | ---: | ---: |",
            *(
                f"| {summary.path} | {summary.format_name} | {summary.documents} | "
                f"{summary.characters} | {summary.pages or ''} |"
                for summary in self.files
            ),
        ]
        severities = self.counts_by_severity()
        counted = ", ".join(f"{count} {name}" for name, count in severities.items())
        lines.extend(["", f"Findings: {counted or 'none'}."])
        for code, (_, heading) in _CODES.items():
            matching = [finding for finding in self.findings if finding.code is code]
            if not matching:
                continue
            lines.extend(["", f"### {heading} ({len(matching)})", ""])
            lines.extend(
                f"- `{finding.where}`" + (f": {finding.detail}" if finding.detail else "")
                for finding in matching[:LISTED_MAXIMUM]
            )
            if len(matching) > LISTED_MAXIMUM:
                lines.append(f"- and {len(matching) - LISTED_MAXIMUM} more")
        return "\n".join(lines) + "\n"


def _segments(
    tree: NumberedSegment, steps: tuple[str, ...]
) -> Iterator[tuple[tuple[str, ...], NumberedSegment]]:
    for child in tree.children:
        child_steps = (*steps, child.step())
        yield child_steps, child
        yield from _segments(child, child_steps)
