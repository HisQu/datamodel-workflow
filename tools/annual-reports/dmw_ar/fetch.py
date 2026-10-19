"""Command line: download the reports of reports.toml and check them against their pins.

    uv run python -m dmw_ar.fetch --output-directory ../../.local/annual-reports/pdf [--pin]

Each PDF is saved as `<report id>.pdf`; one already there is not downloaded again. A file
whose SHA-256 differs from the pinned one is refused and removed if just downloaded. With
`--pin`, an empty `sha256` in reports.toml is filled with the downloaded file's digest;
a pinned one is never changed. Standard library only.
"""

from __future__ import annotations

import argparse
import http.client
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw_ar.convert import DEFAULT_REPORTS_FILE
from dmw_ar.output import file_sha256
from dmw_ar.reports import ReportsFileError, read_reports

if TYPE_CHECKING:
    from dmw_ar.reports import ReportSource

REQUEST_HEADERS: Final = {
    # Some companies' servers refuse requests without the headers a browser sends.
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) dmw-annual-reports/1",
    "Accept": "application/pdf,*/*;q=0.8",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
}
TIMEOUT_SECONDS: Final = 300
DOWNLOAD_ATTEMPTS: Final = 3
"""A server that breaks a download off mid-file is asked again, twice."""
_PDF_SIGNATURE: Final = b"%PDF-"


class FetchError(Exception):
    """A report could not be downloaded, or is not the pinned file."""


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download the reports of reports.toml.")
    parser.add_argument("--reports-file", type=Path, default=DEFAULT_REPORTS_FILE)
    parser.add_argument("--output-directory", type=Path, required=True)
    parser.add_argument("--pin", action="store_true", help="Write digests of unpinned reports.")
    parsed = parser.parse_args(arguments)
    try:
        sources = read_reports(parsed.reports_file)
    except ReportsFileError as error:
        sys.stderr.write(f"error: {error}\n")
        return 1
    parsed.output_directory.mkdir(parents=True, exist_ok=True)
    failed = 0
    for source in sources:
        try:
            digest = fetch_report(source, parsed.output_directory)
        except FetchError as error:
            sys.stderr.write(f"{source.id}: {error}\n")
            failed += 1
            continue
        if not source.sha256 and parsed.pin:
            pin_digest(parsed.reports_file, source.id, digest)
            sys.stdout.write(f"{source.id}: pinned {digest}\n")
        elif not source.sha256:
            sys.stdout.write(f"{source.id}: downloaded, not pinned (use --pin) {digest}\n")
        else:
            sys.stdout.write(f"{source.id}: matches its pin\n")
    return 1 if failed else 0


def fetch_report(source: ReportSource, directory: Path) -> str:
    """Download the report unless present; return its digest after checking the pin."""
    path = directory / source.file_name
    downloaded = False
    if not path.is_file():
        _download(source.url, path)
        downloaded = True
    digest = file_sha256(path)
    if source.sha256 and digest != source.sha256:
        if downloaded:
            path.unlink()
        message = f"SHA-256 {digest} is not the pinned {source.sha256}."
        raise FetchError(message)
    return digest


def pin_digest(reports_file: Path, report_id: str, digest: str) -> None:
    """Fill the empty `sha256 = ""` of one report in reports.toml, changing nothing else."""
    text = reports_file.read_text(encoding="utf-8")
    pattern = re.compile(
        rf'(id = "{re.escape(report_id)}"(?:(?!\[\[reports\]\]).)*?sha256 = )""', re.DOTALL
    )
    updated, count = pattern.subn(rf'\g<1>"{digest}"', text, count=1)
    if count != 1:
        message = f'{reports_file} has no empty sha256 = "" for {report_id}.'
        raise FetchError(message)
    reports_file.write_bytes(updated.encode("utf-8"))


def _download(url: str, path: Path) -> None:
    partial = path.with_suffix(".part")
    for attempt in range(1, DOWNLOAD_ATTEMPTS + 1):
        try:
            _download_once(url, partial)
            break
        except (urllib.error.URLError, http.client.HTTPException, OSError) as error:
            partial.unlink(missing_ok=True)
            if attempt == DOWNLOAD_ATTEMPTS or isinstance(error, urllib.error.HTTPError):
                message = f"download failed after {attempt} attempt(s): {error!r}"
                raise FetchError(message) from error
    with partial.open("rb") as file:
        signature = file.read(len(_PDF_SIGNATURE))
    if signature != _PDF_SIGNATURE:
        partial.unlink()
        message = "the server did not send a PDF (perhaps it refuses scripted downloads)."
        raise FetchError(message)
    partial.replace(path)


def _download_once(url: str, partial: Path) -> None:
    request = urllib.request.Request(url, headers=REQUEST_HEADERS)  # noqa: S310 - https only
    with (
        urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response,  # noqa: S310
        partial.open("wb") as file,
    ):
        written = 0
        while chunk := response.read(1024 * 1024):
            written += file.write(chunk)
        # A connection closed early ends the loop like the end of the file does.
        promised = response.headers.get("Content-Length")
        if promised is not None and written != int(promised):
            received = b""  # the bytes are in the file already
            raise http.client.IncompleteRead(received, int(promised) - written)


if __name__ == "__main__":
    sys.exit(main())
