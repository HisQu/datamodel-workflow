"""One converted report as DMW receives it in its "Ingest a report" Workflow.

The Workflow's tool step (seed item `convert_annual_report`) runs the converter on one PDF
from the PC owner's workspace and hands DMW two things, both made here so the tool item
stays a thin wrapper:

- the corpus import: one JSON Lines file of `{key, text, metadata, segments}` records
  (content D-7), the documents with their pre-cut trees (IN-5), for a corpus whose
  segmentation takes segments from the input (`INPUT_SEGMENTATION`);
- the findings, written for the person who checks them before a curator merges the
  import: the chapters left out, the pages that need OCR, the tables split across pages,
  and every other finding counted by code.
"""

from __future__ import annotations

import json
from collections import Counter
from typing import TYPE_CHECKING, Final

from dmw_ar.findings import FindingCode
from dmw_ar.output import (
    DOCUMENTS_DIRECTORY_NAME,
    FINDINGS_FILE_NAME,
    MANIFEST_FILE_NAME,
    SEGMENTS_DIRECTORY_NAME,
    json_line_bytes,
)

if TYPE_CHECKING:
    from pathlib import Path

    from dmw_ar.output import JsonValue
    from dmw_ar.reports import ReportSource

INPUT_SEGMENTATION: Final[dict[str, JsonValue]] = {
    "document_segment_type": "section",
    "format": "dmw-segmentation/1",
    "rules": {},
    "source": "input",
}
"""The corpus's segmentation: every document brings its own tree (Q-31)."""
_SECTIONS: Final = (
    (FindingCode.SECTION_EXCLUDED, "Chapters left out (about named persons, IN-8)"),
    (FindingCode.PAGE_WITHOUT_TEXT, "Pages without a text layer (need OCR; left out)"),
    (
        FindingCode.TABLE_CONTINUES_ON_NEXT_PAGE,
        "Tables that continue on the next page (kept as two)",
    ),
)


def write_import_records(conversion_directory: Path, report_id: str, target: Path) -> int:
    """Join the report's documents and their pre-cut trees, line by line, into `target`;
    the number of records."""
    documents = conversion_directory / DOCUMENTS_DIRECTORY_NAME / f"{report_id}.jsonl"
    segments = conversion_directory / SEGMENTS_DIRECTORY_NAME / f"{report_id}.jsonl"
    count = 0
    with (
        documents.open(encoding="utf-8") as document_lines,
        segments.open(encoding="utf-8") as segment_lines,
        target.open("wb") as written,
    ):
        for document_line, segment_line in zip(document_lines, segment_lines, strict=True):
            record = json.loads(document_line)
            tree = json.loads(segment_line)
            if tree["key"] != record["key"]:
                message = f"The segments of {record['key']} are out of step."
                raise ValueError(message)
            written.write(json_line_bytes({**record, "segments": tree["segments"]}))
            count += 1
    return count


def findings_report(conversion_directory: Path, source: ReportSource) -> str:
    """The conversion's findings for one report, as Markdown a person reads in DMW."""
    manifest = json.loads((conversion_directory / MANIFEST_FILE_NAME).read_text(encoding="utf-8"))
    report = next(entry for entry in manifest["reports"] if entry["id"] == source.id)
    findings = [
        json.loads(line)
        for line in (conversion_directory / FINDINGS_FILE_NAME)
        .read_text(encoding="utf-8")
        .splitlines()
        if line
    ]
    counts = report.get("counts", {})
    libraries = ", ".join(
        f"{name} {version}" for name, version in manifest["pdf_libraries"].items()
    )
    converter = manifest["converter"]
    lines = [
        f"## {source.company}, {source.title} (`{source.id}`)",
        "",
        f"{counts.get('pages', 0)} PDF pages; {counts.get('documents', 0)} documents (the "
        f"chapters and the outline), {counts.get('tables', 0)} tables, "
        f"{counts.get('characters', 0)} characters of text.",
        f"Converter {converter['name']} {converter['version']} on {libraries}.",
        "",
        "| Severity | Findings |",
        "| --- | --- |",
        *(
            f"| {severity} | {count} |"
            for severity, count in sorted(report.get("findings_by_severity", {}).items())
        ),
    ]
    shown = {code for code, _ in _SECTIONS}
    for code, heading in _SECTIONS:
        lines.extend(["", f"### {heading}", "", *_finding_lines(findings, code)])
    others = Counter(
        (finding["code"], finding["severity"])
        for finding in findings
        if finding["code"] not in shown
    )
    lines.extend(["", "### Other findings", ""])
    if others:
        lines.extend(["| Finding | Severity | Count |", "| --- | --- | --- |"])
        lines.extend(
            f"| {code} | {severity} | {count} |"
            for (code, severity), count in sorted(others.items())
        )
    else:
        lines.append("None.")
    return "\n".join(lines) + "\n"


def _finding_lines(findings: list[dict[str, JsonValue]], code: FindingCode) -> list[str]:
    matching = [finding for finding in findings if finding["code"] == code.value]
    if not matching:
        return ["None."]
    return [f"- {_described(finding)}" for finding in matching]


def _described(finding: dict[str, JsonValue]) -> str:
    detail = finding.get("detail")
    pages = finding.get("pages")
    page_text = _pages(pages) if isinstance(pages, list) and pages else ""
    if isinstance(detail, dict) and isinstance(detail.get("title"), str):
        place = f" (outline {detail['outline_path']})" if "outline_path" in detail else ""
        return f"{detail['title']}{place}{', ' + page_text if page_text else ''}"
    return page_text or "the whole report"


def _pages(pages: list[JsonValue]) -> str:
    numbers = sorted(page for page in pages if isinstance(page, int))
    if len(numbers) == 1:
        return f"PDF page {numbers[0]}"
    if numbers == list(range(numbers[0], numbers[-1] + 1)):
        return f"PDF pages {numbers[0]}-{numbers[-1]}"
    return "PDF pages " + ", ".join(str(number) for number in numbers)
