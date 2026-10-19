"""One converted report as DMW's "Ingest a report" Workflow receives it: the import records
with their pre-cut trees, the readable findings, and the source list given as a value."""

from __future__ import annotations

import json
import tomllib
from typing import TYPE_CHECKING

from dmw_ar.conversion import convert_report_files
from dmw_ar.dmw_import import INPUT_SEGMENTATION, findings_report, write_import_records
from dmw_ar.reading.pdfplumber_reader import PdfplumberReader
from dmw_ar.reports import read_reports, reports_from_value
from tests.conftest import FIXTURES, REPORT_ID

if TYPE_CHECKING:
    from pathlib import Path


def test_the_import_joins_each_document_with_its_pre_cut_tree(
    converted_directory: Path, tmp_path: Path
) -> None:
    target = tmp_path / "documents.jsonl"

    count = write_import_records(converted_directory, REPORT_ID, target)

    records = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
    assert count == len(records) == 6
    assert records[0]["key"] == f"{REPORT_ID}/outline"
    assert {tuple(sorted(record)) for record in records} == {
        ("key", "metadata", "segments", "text")
    }
    for record in records:
        assert record["segments"]["type"] == INPUT_SEGMENTATION["document_segment_type"]
        assert record["segments"]["end"] == len(record["text"])


def test_the_findings_name_left_out_chapters_split_tables_and_pages_without_text(
    converted_directory: Path, fixture_sources: tuple[Path, Path]
) -> None:
    source = read_reports(fixture_sources[1])[0]

    report = findings_report(converted_directory, source)

    assert report.startswith(f"## Fabelwerk AG, Geschäftsbericht 2025 (`{REPORT_ID}`)\n")
    assert "- C Vergütungsbericht (outline 3), PDF page 6" in report
    assert "### Tables that continue on the next page (kept as two)\n\n- PDF page 4" in report
    assert "### Pages without a text layer (need OCR; left out)\n\nNone." in report
    assert "| heading_not_found_on_start_page | warning | 1 |" in report


def test_a_source_list_given_as_a_value_reads_like_the_file(
    fixture_sources: tuple[Path, Path],
) -> None:
    _, reports_file = fixture_sources
    value = tomllib.loads(reports_file.read_text(encoding="utf-8"))

    assert reports_from_value(value) == read_reports(reports_file)


def test_one_pdf_converts_from_any_path(fixture_sources: tuple[Path, Path], tmp_path: Path) -> None:
    pdf_directory, reports_file = fixture_sources
    renamed = tmp_path / "chosen-in-the-workspace.pdf"
    renamed.write_bytes((pdf_directory / f"{REPORT_ID}.pdf").read_bytes())

    run = convert_report_files(
        [(read_reports(reports_file)[0], renamed)], tmp_path / "out", PdfplumberReader()
    )

    assert (
        run.manifest["counts"]
        == json.loads((FIXTURES.parent / "golden" / "manifest.json").read_text(encoding="utf-8"))[
            "counts"
        ]
    )
