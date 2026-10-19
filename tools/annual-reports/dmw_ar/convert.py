"""Command line: convert the reports listed in reports.toml.

    uv run python -m dmw_ar.convert --pdf-directory ../../.local/annual-reports/pdf \
        --output-directory ../../.local/annual-reports/converted [--report bayer-2025-de] \
        [--pages 1-40]

Writes the output (see `output.py`) and `run-report.json` beside it: seconds and peak memory
per report, which are not part of the deterministic output. Prints the run report.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from dmw_ar.conversion import OutputDirectoryNotEmptyError, convert_reports
from dmw_ar.output import RUN_REPORT_FILE_NAME, json_file_bytes
from dmw_ar.process_memory import peak_resident_bytes
from dmw_ar.reading.pdfplumber_reader import PdfplumberReader
from dmw_ar.reports import ReportsFileError, read_reports

DEFAULT_REPORTS_FILE = Path(__file__).resolve().parent.parent / "reports.toml"


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert annual report PDFs into DMW input.")
    parser.add_argument("--reports-file", type=Path, default=DEFAULT_REPORTS_FILE)
    parser.add_argument(
        "--pdf-directory", type=Path, required=True, help="Where fetch put the PDFs."
    )
    parser.add_argument(
        "--output-directory", type=Path, required=True, help="A new or empty directory."
    )
    parser.add_argument(
        "--report", action="append", default=[], metavar="ID", help="Only this report; repeatable."
    )
    parser.add_argument("--pages", default=None, metavar="FIRST-LAST", help="Only these pages.")
    parsed = parser.parse_args(arguments)
    started = time.perf_counter()
    try:
        page_range = _page_range(parsed.pages)
        sources = [
            source
            for source in read_reports(parsed.reports_file)
            if not parsed.report or source.id in parsed.report
        ]
        run = convert_reports(
            sources, parsed.pdf_directory, parsed.output_directory, PdfplumberReader(page_range)
        )
    except (ReportsFileError, OutputDirectoryNotEmptyError, ValueError) as error:
        sys.stderr.write(f"error: {error}\n")
        return 1
    report = {
        "counts": run.manifest["counts"],
        "peak_resident_mebibytes": round(peak_resident_bytes() / 2**20, 1),
        "reports": run.run_report,
        "seconds": round(time.perf_counter() - started, 2),
    }
    (parsed.output_directory / RUN_REPORT_FILE_NAME).write_bytes(json_file_bytes(report))
    sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return 0


def _page_range(text: str | None) -> tuple[int, int] | None:
    if text is None:
        return None
    first, _, last = text.partition("-")
    if not (first.isdigit() and last.isdigit() and 1 <= int(first) <= int(last)):
        message = f"--pages takes FIRST-LAST, such as 1-40, not {text!r}."
        raise ValueError(message)
    return int(first), int(last)


if __name__ == "__main__":
    sys.exit(main())
