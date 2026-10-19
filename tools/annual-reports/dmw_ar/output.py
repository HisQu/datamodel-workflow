"""The converter's output files and their deterministic bytes.

    <output directory>/
      manifest.json                what was converted, from what, by which converter
                                   version; size and SHA-256 of every file
      segmentation.json            the fallback dmw-segmentation/1 configuration (IN-5)
      documents/<report id>.jsonl  import records {key, text, metadata}, one per document
      segments/<report id>.jsonl   {key, segments, fallback_segments}, line by line alike
      tables/<report id>.jsonl     every table's grid, page and box; not imported
      findings.jsonl               everything uncertain, report by report

JSON Lines records are compact JSON with sorted keys; JSON files are sorted, two-space
indented, with one trailing newline, as the server's own files (D-4). Non-ASCII text is
written as it is, lines end in "\\n" only, and nothing holds a time or a machine path.
So the same PDFs, reports.toml, converter version and locked PDF library give the same
bytes. (The JSON writing mirrors `tools/rg/dmw_rg/output.py`; see README.md.)
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Self

if TYPE_CHECKING:
    from pathlib import Path
    from types import TracebackType

MANIFEST_FORMAT: Final = "dmw-annual-reports-conversion/1"
RUN_REPORT_FILE_NAME: Final = "run-report.json"
MANIFEST_FILE_NAME: Final = "manifest.json"
SEGMENTATION_FILE_NAME: Final = "segmentation.json"
FINDINGS_FILE_NAME: Final = "findings.jsonl"
DOCUMENTS_DIRECTORY_NAME: Final = "documents"
SEGMENTS_DIRECTORY_NAME: Final = "segments"
TABLES_DIRECTORY_NAME: Final = "tables"

type JsonValue = (
    str | int | float | bool | list[JsonValue] | tuple[JsonValue, ...] | dict[str, JsonValue] | None
)


def json_line_bytes(value: object) -> bytes:
    """One JSON Lines record: compact, sorted keys, text as it is, one "\\n"."""
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")


def json_file_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


@dataclass(frozen=True, slots=True)
class WrittenFile:
    relative_path: str
    """With forward slashes, relative to the output directory."""
    byte_count: int
    sha256: str
    line_count: int

    def as_json_value(self) -> dict[str, JsonValue]:
        return {
            "bytes": self.byte_count,
            "lines": self.line_count,
            "path": self.relative_path,
            "sha256": self.sha256,
        }


class LineFileWriter:
    """Writes a JSON Lines file in binary, hashing and counting as it goes."""

    def __init__(self, output_directory: Path, relative_path: str) -> None:
        self._relative_path = relative_path
        path = output_directory / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._file = path.open("xb")
        self._sha256 = hashlib.sha256()
        self._byte_count = 0
        self._line_count = 0

    def write_record(self, value: object) -> None:
        line = json_line_bytes(value)
        self._file.write(line)
        self._sha256.update(line)
        self._byte_count += len(line)
        self._line_count += 1

    def close(self) -> WrittenFile:
        self._file.close()
        return WrittenFile(
            relative_path=self._relative_path,
            byte_count=self._byte_count,
            sha256=self._sha256.hexdigest(),
            line_count=self._line_count,
        )

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._file.close()


def write_json_file(output_directory: Path, relative_path: str, value: object) -> WrittenFile:
    content = json_file_bytes(value)
    with (output_directory / relative_path).open("xb") as file:
        file.write(content)
    return WrittenFile(
        relative_path=relative_path,
        byte_count=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
        line_count=content.count(b"\n"),
    )


def file_sha256(path: Path) -> str:
    sha256 = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(1024 * 1024):
            sha256.update(chunk)
    return sha256.hexdigest()
