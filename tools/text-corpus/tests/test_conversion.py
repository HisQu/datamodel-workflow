"""A mixed folder end to end: every reader, the findings, stable keys, and an import the
server's own parser and segment check accept."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import docx
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from dmw_text_corpus.conversion import (
    MAXIMUM_DOCUMENT_CHARACTERS,
    convert,
    input_segmentation,
    source_files,
)
from dmw_text_corpus.convert import main
from dmw_text_corpus.findings import FindingCode
from dmw_text_corpus.reading import read_file
from dmw_text_corpus.rules import default_rules_value, rules_from_value
from tests.server_checks import LIMITS, server_accepts

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

HTML = """<!doctype html><html lang="en"><head><title>A Letter</title>
<style>p {color: red}</style></head><body><h1>Dear friend</h1>
<p>I write from <a href="https://example.invalid">the coast</a>.</p>
<h2>News</h2><p>The weather is fine.</p><script>alert(1)</script></body></html>"""


def _folder(directory: Path) -> Path:
    folder = directory / "corpus"
    (folder / "letters").mkdir(parents=True)
    (folder / "letters" / "one.html").write_text(HTML, encoding="utf-8")
    (folder / "notes.txt").write_bytes("Caf\xe9 notes.\n\nSecond paragraph.".encode("cp1252"))
    (folder / "readme.md").write_text("# Read me\n\nPlain Markdown.\n", encoding="utf-8")
    (folder / "picture.png").write_bytes(b"\x89PNG")
    (folder / "broken.pdf").write_bytes(b"%PDF-1.4 not really")
    (folder / ".hidden.txt").write_text("never read", encoding="utf-8")
    document = docx.Document()
    document.add_heading("Minutes", level=1)
    document.add_paragraph("The meeting opened at noon.")
    document.add_heading("Decisions", level=2)
    document.add_paragraph("None were taken.")
    document.save(str(folder / "minutes.docx"))
    canvas = Canvas(str(folder / "scan.pdf"), pagesize=A4)
    canvas.drawString(72, 750, "First page of the report.")
    canvas.showPage()
    canvas.showPage()  # a page without text, as a scan without OCR has
    canvas.drawString(72, 750, "Third page of the report.")
    canvas.showPage()
    canvas.save()
    return folder


def test_html_becomes_markdown_with_its_title_and_language(tmp_path: Path) -> None:
    folder = _folder(tmp_path)
    format_name, read = read_file(folder / "letters" / "one.html")
    assert format_name == "html"
    assert (
        read.text == "# Dear friend\n\nI write from the coast.\n\n## News\n\nThe weather is fine."
    )
    assert (read.title, read.language) == ("A Letter", "en")


def test_docx_headings_become_markdown_headings(tmp_path: Path) -> None:
    _, read = read_file(_folder(tmp_path) / "minutes.docx")
    assert (
        read.text == "# Minutes\n\nThe meeting opened at noon.\n\n## Decisions\n\nNone were taken."
    )


def test_pdf_pages_are_kept_and_pages_without_text_noted(tmp_path: Path) -> None:
    _, read = read_file(_folder(tmp_path) / "scan.pdf")
    assert read.empty_pages == (2,)
    assert len(read.page_starts) == 3
    third = read.page_starts[2]
    assert read.text[third:].startswith("Third page")


def test_a_folder_converts_into_an_import_the_server_accepts(tmp_path: Path) -> None:
    rules = rules_from_value(default_rules_value())
    target = tmp_path / "documents.jsonl"
    findings = convert(_folder(tmp_path), rules, target)
    content = target.read_bytes()
    trees = server_accepts(content, input_segmentation(rules))
    records = [json.loads(line) for line in content.splitlines()]
    assert [record["key"] for record in records] == [
        "letters/one.html",
        "minutes.docx",
        "notes.txt",
        "readme.md",
        "scan.pdf",
    ]
    assert set(trees) == {record["key"] for record in records}
    by_key = {record["key"]: record for record in records}
    assert by_key["notes.txt"]["text"] == "Café notes.\n\nSecond paragraph."
    assert json.loads(by_key["scan.pdf"]["metadata"]["pages"])[0] == [1, "", 0]
    assert by_key["letters/one.html"]["metadata"]["language"] == "en"
    codes = {(finding.code, finding.where) for finding in findings.findings}
    assert (FindingCode.FILE_SKIPPED, "picture.png") in codes
    assert (FindingCode.FILE_UNREADABLE, "broken.pdf") in codes
    assert (FindingCode.PAGES_WITHOUT_TEXT, "scan.pdf") in codes
    assert (FindingCode.READER_NOTE, "notes.txt") in codes
    report = findings.report("Test")
    assert "5 of 5 files made 5 documents" in report
    assert "| paragraph |" in report


def test_progress_counts_the_files_done_of_all_from_none_to_every_one(tmp_path: Path) -> None:
    """F67, BA12-03: the caller hears how far the conversion is, file by file, skipped and
    unreadable files included, so a progress bar reaches its end."""
    folder = _folder(tmp_path)
    heard: list[tuple[int, int]] = []
    convert(
        folder,
        rules_from_value(default_rules_value()),
        tmp_path / "documents.jsonl",
        progress=lambda done, total: heard.append((done, total)),
    )
    total = len(source_files(folder))
    assert total > 1
    assert heard == [(done, total) for done in range(total + 1)]


def test_the_same_folder_gives_the_same_bytes(tmp_path: Path) -> None:
    folder = _folder(tmp_path)
    first, second = tmp_path / "first", tmp_path / "second"
    assert main(["--source", str(folder), "--output-directory", str(first)]) == 0
    assert main(["--source", str(folder), "--output-directory", str(second)]) == 0
    for name in ("documents.jsonl", "segmentation.json", "findings.md"):
        assert (first / name).read_bytes() == (second / name).read_bytes()


def test_the_command_refuses_a_full_output_directory(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "x").write_text("x", encoding="utf-8")
    assert main(["--source", str(tmp_path), "--output-directory", str(tmp_path / "out")]) == 1
    assert "not empty" in capsys.readouterr().err


def test_the_document_size_limit_is_the_servers() -> None:
    assert LIMITS.maximum_document_characters == MAXIMUM_DOCUMENT_CHARACTERS
