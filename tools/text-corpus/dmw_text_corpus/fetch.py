"""Command line: download a pinned example corpus and check every file against its pin.

    uv run python -m dmw_text_corpus.fetch --example examples/shakespeare-plays.toml \
        --output-directory ../../.local/text-corpus/shakespeare-plays [--pin]

An example file names its corpus's licence and, per file, its name, URL and SHA-256:

    format = "dmw-text-corpus-example/1"
    licence = "Public domain"
    [[files]]
    name = "hamlet.txt"
    url = "https://…"
    sha256 = "…"

A file already there is not downloaded again; one whose SHA-256 differs from its pin is
refused, and removed if just downloaded. With `--pin`, an empty `sha256` is filled with the
downloaded file's digest. Standard library only.
"""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
import urllib.request
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

from dmw_text_corpus.output import file_sha256

EXAMPLE_FORMAT: Final = "dmw-text-corpus-example/1"
TIMEOUT_SECONDS: Final = 120
REQUEST_HEADERS: Final = {"User-Agent": "dmw-text-corpus/1 (example corpus download)"}


class FetchError(Exception):
    """A file could not be downloaded, or is not the pinned file."""


@dataclass(frozen=True, slots=True)
class ExampleFile:
    name: str
    url: str
    sha256: str


def read_example(path: Path) -> tuple[ExampleFile, ...]:
    value = tomllib.loads(path.read_text(encoding="utf-8"))
    if value.get("format") != EXAMPLE_FORMAT:
        message = f"{path} is not a {EXAMPLE_FORMAT} file."
        raise FetchError(message)
    files = tuple(
        ExampleFile(str(entry["name"]), str(entry["url"]), str(entry.get("sha256", "")))
        for entry in value.get("files", [])
    )
    for entry in files:
        name = PurePosixPath(entry.name)
        if name.is_absolute() or ".." in name.parts or not entry.url.startswith("https://"):
            message = f"{entry.name}: a relative name and an https URL, please."
            raise FetchError(message)
    return files


def fetch_file(entry: ExampleFile, directory: Path) -> str:
    """Download the file unless present; its digest after checking the pin."""
    path = directory / entry.name
    downloaded = not path.is_file()
    if downloaded:
        _download(entry.url, path)
    digest = file_sha256(path)
    if entry.sha256 and digest != entry.sha256:
        if downloaded:
            path.unlink()
        message = f"SHA-256 {digest} is not the pinned {entry.sha256}."
        raise FetchError(message)
    return digest


def _download(url: str, path: Path) -> None:
    """Into `<name>.part` first, so a broken-off download never looks like a file
    (mirrors `tools/annual-reports/dmw_ar/fetch.py`, without its PDF check)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f"{path.name}.part")
    request = urllib.request.Request(url, headers=REQUEST_HEADERS)  # noqa: S310 - https only
    with (
        urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response,  # noqa: S310
        partial.open("wb") as file,
    ):
        written = 0
        while chunk := response.read(1024 * 1024):
            written += file.write(chunk)
        promised = response.headers.get("Content-Length")
    if promised is not None and written != int(promised):
        partial.unlink()
        message = f"the download stopped after {written} of {promised} bytes"
        raise FetchError(message)
    partial.replace(path)


def pin_digest(example: Path, name: str, digest: str) -> None:
    """Fill the empty `sha256 = ""` of one file, changing nothing else."""
    text = example.read_text(encoding="utf-8")
    pattern = re.compile(
        rf'(name = "{re.escape(name)}"(?:(?!\[\[files\]\]).)*?sha256 = )""', re.DOTALL
    )
    updated, count = pattern.subn(rf'\g<1>"{digest}"', text, count=1)
    if count != 1:
        message = f'{example} has no empty sha256 = "" for {name}.'
        raise FetchError(message)
    example.write_bytes(updated.encode("utf-8"))


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download a pinned example corpus.")
    parser.add_argument("--example", type=Path, required=True)
    parser.add_argument("--output-directory", type=Path, required=True)
    parser.add_argument("--pin", action="store_true", help="Write digests of unpinned files.")
    parsed = parser.parse_args(arguments)
    try:
        files = read_example(parsed.example)
    except (FetchError, OSError, KeyError) as error:
        sys.stderr.write(f"error: {error}\n")
        return 1
    failed = 0
    for entry in files:
        try:
            digest = fetch_file(entry, parsed.output_directory)
        except (FetchError, OSError) as error:
            sys.stderr.write(f"{entry.name}: {error}\n")
            failed += 1
            continue
        if not entry.sha256 and parsed.pin:
            pin_digest(parsed.example, entry.name, digest)
            sys.stdout.write(f"{entry.name}: pinned {digest}\n")
        elif not entry.sha256:
            sys.stdout.write(f"{entry.name}: not pinned (use --pin) {digest}\n")
        else:
            sys.stdout.write(f"{entry.name}: matches its pin\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
