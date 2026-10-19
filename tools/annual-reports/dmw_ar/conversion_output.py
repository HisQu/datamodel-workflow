"""Read a finished conversion back, for the dry run and the upload. Standard library only.

Opening a conversion checks every file against the hash in its manifest, so neither the
dry run nor the upload ever works on a half-written or edited output.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw_ar.output import MANIFEST_FILE_NAME, MANIFEST_FORMAT, file_sha256

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


class ConversionOutputError(Exception):
    """The directory does not hold a complete, unchanged conversion."""


@dataclass(frozen=True, slots=True)
class OutputFile:
    path: Path
    line_count: int

    def lines(self) -> Iterator[bytes]:
        """The file's lines, each with its "\\n", one at a time."""
        with self.path.open("rb") as file:
            yield from file


@dataclass(frozen=True, slots=True)
class ReportOutput:
    report_id: str
    documents: OutputFile
    segments: OutputFile


@dataclass(frozen=True, slots=True)
class ConversionOutput:
    directory: Path
    segmentation_text: str
    reports: tuple[ReportOutput, ...]
    """Only the reports that were converted (not left out by an error)."""


def open_conversion(directory: Path) -> ConversionOutput:
    manifest_path = directory / MANIFEST_FILE_NAME
    if not manifest_path.is_file():
        message = f"{directory} has no {MANIFEST_FILE_NAME}; convert first."
        raise ConversionOutputError(message)
    manifest = _object(json.loads(manifest_path.read_bytes()), "manifest")
    if manifest.get("format") != MANIFEST_FORMAT:
        message = f"{manifest_path} is not a {MANIFEST_FORMAT} manifest."
        raise ConversionOutputError(message)
    segmentation = _checked_file(directory, manifest.get("segmentation"))
    _checked_file(directory, manifest.get("findings"))
    reports = []
    for value in _list(manifest.get("reports"), "reports"):
        report = _object(value, "report")
        files = report.get("files")
        if files is None:
            continue
        files = _object(files, "files")
        _checked_file(directory, files.get("tables"))
        reports.append(
            ReportOutput(
                report_id=str(report.get("id")),
                documents=_checked_file(directory, files.get("documents")),
                segments=_checked_file(directory, files.get("segments")),
            )
        )
    return ConversionOutput(
        directory=directory,
        segmentation_text=segmentation.path.read_text(encoding="utf-8"),
        reports=tuple(reports),
    )


def _checked_file(directory: Path, value: object) -> OutputFile:
    described = _object(value, "file entry")
    relative_path = described.get("path")
    if not isinstance(relative_path, str):
        message = "The manifest names a file without a path."
        raise ConversionOutputError(message)
    path = directory / relative_path
    if not path.is_file():
        message = f"{relative_path} is missing from {directory}."
        raise ConversionOutputError(message)
    if file_sha256(path) != described.get("sha256"):
        message = f"{relative_path} does not match its manifest hash."
        raise ConversionOutputError(message)
    line_count = described.get("lines")
    if not isinstance(line_count, int):
        message = f"The manifest gives no line count for {relative_path}."
        raise ConversionOutputError(message)
    return OutputFile(path=path, line_count=line_count)


def _object(value: object, what: str) -> dict[str, object]:
    if not isinstance(value, dict):
        message = f"The manifest's {what} is not an object."
        raise ConversionOutputError(message)
    return {str(name): member for name, member in value.items()}


def _list(value: object, what: str) -> list[object]:
    if not isinstance(value, list):
        message = f"The manifest's {what} is not a list."
        raise ConversionOutputError(message)
    return list(value)
