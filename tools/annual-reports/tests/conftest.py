"""Shared fixtures: the fictional Fabelwerk report as a PDF, its pinned source list, and its
conversion. Golden outputs of that conversion are in `tests/golden/`; regenerate them with

    uv run python -m tests.golden
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Final

import pytest

from dmw_ar.conversion import convert_reports
from dmw_ar.fetch import pin_digest
from dmw_ar.output import file_sha256
from dmw_ar.reading.pdfplumber_reader import PdfplumberReader
from dmw_ar.reports import read_reports
from tests.fixtures.fabelwerk import build_fixture_pdf

FIXTURES: Final = Path(__file__).parent / "fixtures"
GOLDEN_DIRECTORY: Final = Path(__file__).parent / "golden"
REPORT_ID: Final = "fabelwerk-2025-de"


def prepare_fixture(directory: Path) -> tuple[Path, Path]:
    """The fixture PDF and a reports.toml that pins it, both in `directory`."""
    pdf_directory = directory / "pdf"
    pdf_directory.mkdir(parents=True)
    pdf_path = pdf_directory / f"{REPORT_ID}.pdf"
    build_fixture_pdf(pdf_path)
    reports_file = directory / "reports.toml"
    shutil.copyfile(FIXTURES / "reports.toml", reports_file)
    pin_digest(reports_file, REPORT_ID, file_sha256(pdf_path))
    return pdf_directory, reports_file


def convert_fixture(pdf_directory: Path, reports_file: Path, output_directory: Path) -> None:
    convert_reports(read_reports(reports_file), pdf_directory, output_directory, PdfplumberReader())


@pytest.fixture(scope="session")
def fixture_sources(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    return prepare_fixture(tmp_path_factory.mktemp("fixture"))


@pytest.fixture(scope="session")
def converted_directory(
    fixture_sources: tuple[Path, Path], tmp_path_factory: pytest.TempPathFactory
) -> Path:
    output_directory = tmp_path_factory.mktemp("converted") / "output"
    convert_fixture(*fixture_sources, output_directory)
    return output_directory
