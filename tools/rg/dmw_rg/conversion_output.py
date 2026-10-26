"""Read a finished conversion back, for the dry run and the upload.

Opening a conversion checks every file against the hash in its manifest, so neither the
dry run nor the upload ever works on a half-written or edited output.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw_rg.output import MANIFEST_FILE_NAME, MANIFEST_FORMAT, file_sha256

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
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
class VolumeSource:
    """The source file a volume was converted from, with the SHA-256 of the bytes read."""

    path: str
    sha256: str


@dataclass(frozen=True, slots=True)
class VolumeOutput:
    name: str
    documents: OutputFile
    expected_segments: OutputFile
    source: VolumeSource


@dataclass(frozen=True, slots=True)
class ConversionOutput:
    directory: Path
    converter_version: str
    segmentation_text: str
    volumes: tuple[VolumeOutput, ...]

    @property
    def document_count(self) -> int:
        return sum(volume.documents.line_count for volume in self.volumes)


def open_conversion(directory: Path) -> ConversionOutput:
    manifest_path = directory / MANIFEST_FILE_NAME
    if not manifest_path.is_file():
        message = f"{directory} has no {MANIFEST_FILE_NAME}; convert first."
        raise ConversionOutputError(message)
    manifest = _object(json.loads(manifest_path.read_bytes()), "manifest")
    if manifest.get("format") != MANIFEST_FORMAT:
        message = f"{manifest_path} is not a {MANIFEST_FORMAT} manifest."
        raise ConversionOutputError(message)
    converter = _object(manifest.get("converter"), "converter")
    segmentation = _checked_file(directory, manifest.get("segmentation"))
    _checked_file(directory, manifest.get("findings"))
    volumes = []
    for value in _list(manifest.get("volumes"), "volumes"):
        volume = _object(value, "volume")
        source = _object(volume.get("source"), "volume source")
        volumes.append(
            VolumeOutput(
                name=_string(volume.get("name"), "volume name"),
                documents=_checked_file(directory, volume.get("documents")),
                expected_segments=_checked_file(directory, volume.get("segments")),
                source=VolumeSource(
                    path=_string(source.get("path"), "source path"),
                    sha256=_string(source.get("sha256"), "source hash"),
                ),
            )
        )
    return ConversionOutput(
        directory=directory,
        converter_version=_string(converter.get("version"), "converter version"),
        segmentation_text=segmentation.path.read_text(encoding="utf-8"),
        volumes=tuple(volumes),
    )


@dataclass(frozen=True, slots=True)
class ChunkLimits:
    """Bounds of one import request, the server's `content` limits or smaller."""

    maximum_bytes: int
    maximum_documents: int


def chunk_documents[Item](
    items: Iterable[Item], limits: ChunkLimits, *, line_of: Callable[[Item], bytes]
) -> Iterator[list[Item]]:
    """The items, one per document, grouped in order into chunks whose document lines
    (`line_of`) stay within the limits."""
    chunk: list[Item] = []
    chunk_bytes = 0
    for item in items:
        line_bytes = len(line_of(item))
        if line_bytes > limits.maximum_bytes:
            message = f"one document line has {line_bytes} bytes, over the chunk limit"
            raise ValueError(message)
        if chunk and (
            chunk_bytes + line_bytes > limits.maximum_bytes
            or len(chunk) >= limits.maximum_documents
        ):
            yield chunk
            chunk, chunk_bytes = [], 0
        chunk.append(item)
        chunk_bytes += line_bytes
    if chunk:
        yield chunk


def _checked_file(directory: Path, value: object) -> OutputFile:
    described = _object(value, "file entry")
    relative_path = _string(described.get("path"), "file path")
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


def _string(value: object, what: str) -> str:
    if not isinstance(value, str):
        message = f"The manifest's {what} is not text."
        raise ConversionOutputError(message)
    return value
