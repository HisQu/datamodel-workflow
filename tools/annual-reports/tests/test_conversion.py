"""The fixture report converted end to end: golden bytes, documents, metadata, findings."""

from __future__ import annotations

import json
from bisect import bisect_right
from typing import TYPE_CHECKING

import pytest

from dmw_ar.conversion import OutputDirectoryNotEmptyError, convert_reports
from dmw_ar.conversion_output import ConversionOutputError, open_conversion
from dmw_ar.findings import FindingCode
from dmw_ar.reading.pdfplumber_reader import PdfplumberReader
from dmw_ar.reports import read_reports
from tests.conftest import GOLDEN_DIRECTORY, REPORT_ID, convert_fixture

if TYPE_CHECKING:
    from pathlib import Path

RUN_REPORT = "run-report.json"


def _files(directory: Path) -> dict[str, bytes]:
    return {
        path.relative_to(directory).as_posix(): path.read_bytes()
        for path in sorted(directory.rglob("*"))
        if path.is_file() and path.name != RUN_REPORT
    }


def _documents(directory: Path) -> dict[str, dict[str, object]]:
    lines = (directory / "documents" / f"{REPORT_ID}.jsonl").read_text(encoding="utf-8")
    records = [json.loads(line) for line in lines.splitlines()]
    return {str(record["key"]): record for record in records}


def _findings(directory: Path) -> list[dict[str, object]]:
    lines = (directory / "findings.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def test_the_output_matches_the_golden_files_byte_for_byte(converted_directory: Path) -> None:
    assert _files(converted_directory) == _files(GOLDEN_DIRECTORY)


def test_the_same_input_gives_the_same_bytes(
    fixture_sources: tuple[Path, Path], converted_directory: Path, tmp_path: Path
) -> None:
    second = tmp_path / "second"
    convert_fixture(*fixture_sources, second)
    assert _files(second) == _files(converted_directory)
    assert b"\r\n" not in b"".join(_files(second).values())


def test_one_document_per_chapter_plus_front_matter_and_outline(
    converted_directory: Path,
) -> None:
    assert list(_documents(converted_directory)) == [
        f"{REPORT_ID}/outline",
        f"{REPORT_ID}/0",
        f"{REPORT_ID}/1.1",
        f"{REPORT_ID}/1.2",
        f"{REPORT_ID}/2.1",
        f"{REPORT_ID}/4",
    ]


def test_the_chapter_about_a_person_is_left_out(converted_directory: Path) -> None:
    everything = "".join(str(record["text"]) for record in _documents(converted_directory).values())
    assert "Erika Beispiel" not in everything
    outline = str(_documents(converted_directory)[f"{REPORT_ID}/outline"]["text"])
    assert "3 C Vergütungsbericht · S. 7 (PDF 6) · excluded" in outline
    assert f"1.1 1. Grundlagen des Konzerns · S. 3 (PDF 2) · {REPORT_ID}/1.1" in outline


def test_metadata_maps_every_offset_to_its_page(converted_directory: Path) -> None:
    record = _documents(converted_directory)[f"{REPORT_ID}/2.1"]
    metadata = record["metadata"]
    assert isinstance(metadata, dict)
    assert metadata["part"] == "B Konzernabschluss"
    assert metadata["part_type"] == "notes"
    assert metadata["section"] == "Anhang"
    assert (metadata["pdf_pages"], metadata["printed_pages"]) == ("4-5", "5-6")
    pages = json.loads(metadata["pages"])
    text = str(record["text"])
    offsets = [offset for _, _, offset in pages]

    def page_of(snippet: str) -> int:
        return int(pages[bisect_right(offsets, text.index(snippet)) - 1][0])

    assert page_of("| Software | 3 | 5 |") == 4
    assert page_of("| Patente | 8 | 15 |") == 5


def test_text_layout_headings_lists_tables_and_hyphenation(converted_directory: Path) -> None:
    documents = _documents(converted_directory)
    foundations = str(documents[f"{REPORT_ID}/1.1"]["text"])
    assert foundations.startswith("# 1. Grundlagen des Konzerns\n\n")
    assert "\n\n## 1.1 Immaterielle Ressourcen\n\n" in foundations
    assert "Das Unternehmensziel ist" in foundations
    assert "Die Forschungs- und Entwicklungskosten" in foundations
    assert "– Patente und Lizenzen\n– Kundenbeziehungen\n– die Marke Fabelwerk" in foundations
    notes = str(documents[f"{REPORT_ID}/2.1"]["text"])
    assert (
        "Entwicklung der immateriellen Vermögenswerte\n| in Mio. € | 2025 | 2024 |\n"
        "| Geschäfts- oder Firmenwert | 1.234 | 1.100 |"
    ) in notes
    assert "| Marken ¦ Lizenzen | 78 | – |" in notes


def test_two_columns_read_in_order_and_the_margin_note_after(converted_directory: Path) -> None:
    text = str(_documents(converted_directory)[f"{REPORT_ID}/1.2"]["text"])
    blocks = text.split("\n\n")
    assert blocks[0] == "# 2. Wirtschaftsbericht"
    assert "in den Geschäftsbereichen klar verankert bleibt." in blocks[1]
    assert blocks[1].endswith("auch wenn sie nicht in der Bilanz steht.")
    assert blocks[2] == "Randnotiz: siehe Anhang 14"


def test_findings_name_what_is_uncertain(converted_directory: Path) -> None:
    found = {
        (str(finding["code"]), tuple(pages))
        for finding in _findings(converted_directory)
        if isinstance(pages := finding["pages"], list)
    }
    assert (FindingCode.HEADING_NOT_FOUND_ON_START_PAGE.value, (6,)) in found
    assert (FindingCode.SECTION_EXCLUDED.value, (6,)) in found
    assert (FindingCode.TABLE_CONTINUES_ON_NEXT_PAGE.value, (4,)) in found
    assert (FindingCode.ROTATED_TEXT_LEFT_OUT.value, (3,)) in found
    assert (FindingCode.COLUMNS_DETECTED.value, (3,)) in found
    assert (FindingCode.PIPE_IN_CELL.value, ()) in found
    assert (FindingCode.PAGE_FURNITURE_REMOVED.value, ()) in found


def test_a_small_size_limit_splits_a_chapter(
    fixture_sources: tuple[Path, Path], tmp_path: Path
) -> None:
    pdf_directory, reports_file = fixture_sources
    limited = tmp_path / "reports.toml"
    limited.write_bytes(
        reports_file.read_bytes().replace(
            b"maximum_document_characters = 400000", b"maximum_document_characters = 300"
        )
    )
    convert_reports(read_reports(limited), pdf_directory, tmp_path / "out", PdfplumberReader())
    keys = list(_documents(tmp_path / "out"))
    assert f"{REPORT_ID}/1.1.0" in keys
    assert f"{REPORT_ID}/1.1.1" in keys
    assert f"{REPORT_ID}/1.1" not in keys
    codes = {finding["code"] for finding in _findings(tmp_path / "out")}
    assert FindingCode.DOCUMENT_SPLIT_FOR_SIZE.value in codes


def test_a_changed_pdf_is_refused(fixture_sources: tuple[Path, Path], tmp_path: Path) -> None:
    pdf_directory, reports_file = fixture_sources
    changed = tmp_path / "pdf"
    changed.mkdir()
    pdf = (pdf_directory / f"{REPORT_ID}.pdf").read_bytes()
    (changed / f"{REPORT_ID}.pdf").write_bytes(pdf + b"\n%changed\n")
    convert_reports(read_reports(reports_file), changed, tmp_path / "out", PdfplumberReader())
    [finding] = _findings(tmp_path / "out")
    assert finding["code"] == FindingCode.SOURCE_HASH_MISMATCH.value
    assert not (tmp_path / "out" / "documents").exists()


def test_an_edited_output_and_a_used_directory_are_refused(
    fixture_sources: tuple[Path, Path], tmp_path: Path
) -> None:
    output = tmp_path / "out"
    convert_fixture(*fixture_sources, output)
    with pytest.raises(OutputDirectoryNotEmptyError):
        convert_fixture(*fixture_sources, output)
    documents = output / "documents" / f"{REPORT_ID}.jsonl"
    documents.write_bytes(documents.read_bytes().replace(b"Fabelwerk", b"Fabelwirk"))
    with pytest.raises(ConversionOutputError, match="does not match its manifest hash"):
        open_conversion(output)
