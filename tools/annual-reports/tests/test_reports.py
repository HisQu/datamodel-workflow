"""reports.toml: validation, settings, part types, exclusions, and pinning a digest."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw_ar.fetch import FetchError, fetch_report, pin_digest
from dmw_ar.reports import ReportsFileError, read_reports
from tests.conftest import FIXTURES, REPORT_ID

if TYPE_CHECKING:
    from pathlib import Path


def test_the_committed_demo_list_is_valid_and_pinned() -> None:
    sources = read_reports(FIXTURES.parent.parent / "reports.toml")
    assert [source.id for source in sources] == [
        "bayer-2025-de",
        "bayer-2024-de",
        "mercedes-benz-2025-de",
        "mercedes-benz-2024-de",
        "sap-2025-de",
        "sap-2024-de",
    ]
    assert all(len(source.sha256) == 64 for source in sources)
    bayer = sources[0]
    assert bayer.is_excluded("C Vergütungsbericht")
    assert bayer.is_excluded("Der Vorstand")
    assert bayer.is_excluded("Brief an die Aktionäre")
    assert bayer.is_excluded("34. Gesamtbezüge des Vorstands und des Aufsichtsrats")
    # Bayer's outline writes the "ü" as "u" and a combining diaeresis (NFD).
    assert bayer.is_excluded("34. Gesamtbezu\u0308ge des Vorstands und des Aufsichtsrats")
    assert not bayer.is_excluded("Vorstandsvergütung im Anhang erläutert")
    assert bayer.part_type_of(["Erläuterungen zur Bilanz", "B Konzernabschluss"]) == "notes"
    assert bayer.part_type_of(["1. Grundlagen", "A Zusammengefasster Lagebericht"]) == (
        "management_report"
    )
    assert bayer.part_type_of(["Impressum"]) == "other"


def test_invalid_entries_are_refused(tmp_path: Path) -> None:
    text = (FIXTURES / "reports.toml").read_text(encoding="utf-8")
    broken = tmp_path / "reports.toml"
    broken.write_text(text.replace('url = "https://', 'url = "http://'), encoding="utf-8")
    with pytest.raises(ReportsFileError, match="https"):
        read_reports(broken)
    broken.write_text(text.replace('"(?i)vergütungsbericht"', '"(unclosed"'), encoding="utf-8")
    with pytest.raises(ReportsFileError, match="not valid"):
        read_reports(broken)


def test_pinning_fills_an_empty_digest_only(tmp_path: Path) -> None:
    reports_file = tmp_path / "reports.toml"
    reports_file.write_bytes((FIXTURES / "reports.toml").read_bytes())
    pin_digest(reports_file, REPORT_ID, "a" * 64)
    assert read_reports(reports_file)[0].sha256 == "a" * 64
    with pytest.raises(FetchError):
        pin_digest(reports_file, REPORT_ID, "b" * 64)


def test_a_present_file_with_another_digest_is_refused(tmp_path: Path) -> None:
    reports_file = tmp_path / "reports.toml"
    reports_file.write_bytes((FIXTURES / "reports.toml").read_bytes())
    pin_digest(reports_file, REPORT_ID, "a" * 64)
    [source] = read_reports(reports_file)
    (tmp_path / source.file_name).write_bytes(b"%PDF-1.4 not the pinned file")
    with pytest.raises(FetchError, match="not the pinned"):
        fetch_report(source, tmp_path)
    assert (tmp_path / source.file_name).exists()
