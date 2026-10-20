"""Convert the RG volume files into DMW import input, one entry at a time.

Memory stays bounded by one entry plus the set of RG IDs seen so far (to find duplicates
across volumes). Output layout and byte rules: `output.py`.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from dmw_rg import CONVERTER_NAME, CONVERTER_VERSION
from dmw_rg.documents import (
    DOCUMENT_SEGMENT_TYPE,
    HEAD_SEGMENT_TYPE,
    SEGMENTATION,
    SUBENTRY_SEGMENT_TYPE,
    RgDocument,
    compose_document,
)
from dmw_rg.findings import Finding, FindingCode
from dmw_rg.output import (
    DOCUMENTS_DIRECTORY_NAME,
    EXPECTED_SEGMENTS_FORMAT,
    FINDINGS_FILE_NAME,
    MANIFEST_FILE_NAME,
    MANIFEST_FORMAT,
    SEGMENTATION_FILE_NAME,
    SEGMENTS_DIRECTORY_NAME,
    LineFileWriter,
    write_json_file,
)
from dmw_rg.provenance import source_commit, source_generation
from dmw_rg.source import RgVolume, VolumeReader, find_volumes

if TYPE_CHECKING:
    from pathlib import Path

    from dmw_rg.output import JsonValue
    from dmw_rg.source import ReadEntry

_LEADING_NUMBER: Final = re.compile(r"[0-9]+")


class OutputDirectoryNotEmptyError(Exception):
    """The converter writes only into a new or empty directory, so it never mixes runs."""


@dataclass(slots=True)
class _Counts:
    entries: int = 0
    documents: int = 0
    head_segments: int = 0
    subentry_segments: int = 0
    source_subentries: int = 0
    entity_annotations_not_carried: int = 0
    text_characters: int = 0
    findings_by_code: Counter[str] = field(default_factory=Counter)
    findings_by_severity: Counter[str] = field(default_factory=Counter)

    def add(self, other: _Counts) -> None:
        self.entries += other.entries
        self.documents += other.documents
        self.head_segments += other.head_segments
        self.subentry_segments += other.subentry_segments
        self.source_subentries += other.source_subentries
        self.entity_annotations_not_carried += other.entity_annotations_not_carried
        self.text_characters += other.text_characters
        self.findings_by_code.update(other.findings_by_code)
        self.findings_by_severity.update(other.findings_by_severity)

    def as_json_value(self) -> dict[str, JsonValue]:
        return {
            "documents": self.documents,
            "entity_annotations_not_carried": self.entity_annotations_not_carried,
            "entries": self.entries,
            "entries_left_out": self.entries - self.documents,
            "findings_by_code": dict(sorted(self.findings_by_code.items())),
            "findings_by_severity": dict(sorted(self.findings_by_severity.items())),
            "segments": {
                DOCUMENT_SEGMENT_TYPE: self.documents,
                HEAD_SEGMENT_TYPE: self.head_segments,
                SUBENTRY_SEGMENT_TYPE: self.subentry_segments,
                "total": self.documents + self.head_segments + self.subentry_segments,
            },
            "source_subentries": self.source_subentries,
            "text_characters": self.text_characters,
        }


def convert_corpus(source_directory: Path, output_directory: Path) -> dict[str, JsonValue]:
    """Convert every volume in the source directory; return the manifest written."""
    _require_empty(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    volumes = find_volumes(source_directory)
    generation = source_generation(volumes[0].path.parent)
    segmentation_file = write_json_file(output_directory, SEGMENTATION_FILE_NAME, SEGMENTATION)
    total = _Counts()
    seen_keys: set[str] = set()
    volume_values: list[JsonValue] = []
    with LineFileWriter(output_directory, FINDINGS_FILE_NAME) as findings_writer:
        for volume in volumes:
            counts, volume_value = _convert_volume(
                volume, output_directory, findings_writer, seen_keys
            )
            total.add(counts)
            volume_values.append(volume_value)
        findings_file = findings_writer.close()
    manifest: dict[str, JsonValue] = {
        "converter": {"name": CONVERTER_NAME, "version": CONVERTER_VERSION},
        "counts": total.as_json_value(),
        "expected_segments_format": EXPECTED_SEGMENTS_FORMAT,
        "findings": findings_file.as_json_value(),
        "format": MANIFEST_FORMAT,
        "source_commit": source_commit(volumes[0].path.parent),
        "segmentation": segmentation_file.as_json_value(),
        "volumes": volume_values,
    }
    if generation is not None:
        manifest["source_generation"] = generation
    write_json_file(output_directory, MANIFEST_FILE_NAME, manifest)
    return manifest


def _convert_volume(
    volume: RgVolume,
    output_directory: Path,
    findings_writer: LineFileWriter,
    seen_keys: set[str],
) -> tuple[_Counts, JsonValue]:
    counts = _Counts()
    reader = VolumeReader(volume)
    documents_path = f"{DOCUMENTS_DIRECTORY_NAME}/{volume.stem}.jsonl"
    segments_path = f"{SEGMENTS_DIRECTORY_NAME}/{volume.stem}.jsonl"
    with (
        LineFileWriter(output_directory, documents_path) as documents_writer,
        LineFileWriter(output_directory, segments_path) as segments_writer,
    ):
        previous_number: int | None = None
        for read in reader.entries():
            counts.entries += 1
            findings = list(read.findings)
            number = _leading_number(read.rg_id)
            if number is not None:
                if previous_number is not None and number <= previous_number:
                    findings.append(Finding(FindingCode.KEY_OUT_OF_ORDER, read.rg_id))
                previous_number = number
            document = _document_of(read, volume, seen_keys, findings, counts)
            if document is not None:
                documents_writer.write_record(_document_record(document))
                segments_writer.write_record(_segments_record(document))
            for finding in findings:
                findings_writer.write_record(finding.as_json_value(volume.name))
                counts.findings_by_code[finding.code.value] += 1
                counts.findings_by_severity[finding.severity.value] += 1
        documents_file = documents_writer.close()
        segments_file = segments_writer.close()
    volume_value: dict[str, JsonValue] = {
        "counts": counts.as_json_value(),
        "documents": documents_file.as_json_value(),
        "name": volume.name,
        "segments": segments_file.as_json_value(),
        "source": {
            "bytes": reader.byte_count,
            "path": volume.path.name,
            "sha256": reader.sha256,
        },
    }
    return counts, volume_value


def _document_of(
    read: ReadEntry,
    volume: RgVolume,
    seen_keys: set[str],
    findings: list[Finding],
    counts: _Counts,
) -> RgDocument | None:
    if read.rg_id in seen_keys:
        findings.append(Finding(FindingCode.DUPLICATE_KEY, read.rg_id))
        return None
    seen_keys.add(read.rg_id)
    if read.entry is None:
        return None
    counts.source_subentries += len(read.entry.subentries)
    counts.entity_annotations_not_carried += read.entry.entity_annotation_count
    composed = compose_document(read.entry, volume)
    findings.extend(composed.findings)
    document = composed.document
    if document is None:
        return None
    counts.documents += 1
    counts.text_characters += len(document.text)
    for segment in document.segments:
        if segment.segment_type == HEAD_SEGMENT_TYPE:
            counts.head_segments += 1
        else:
            counts.subentry_segments += 1
    return document


def _document_record(document: RgDocument) -> dict[str, JsonValue]:
    """One line of import input (D-7)."""
    return {"key": document.key, "metadata": dict(document.metadata), "text": document.text}


def _segments_record(document: RgDocument) -> dict[str, JsonValue]:
    return {
        "key": document.key,
        "segments": [
            {
                "end": segment.end,
                "ordinal": segment.ordinal,
                "source_number": segment.source_number,
                "start": segment.start,
                "type": segment.segment_type,
            }
            for segment in document.segments
        ],
    }


def _leading_number(key: str) -> int | None:
    match = _LEADING_NUMBER.match(key)
    return int(match.group()) if match else None


def _require_empty(output_directory: Path) -> None:
    if output_directory.exists() and any(output_directory.iterdir()):
        message = f"{output_directory} is not empty; remove it or name a new directory."
        raise OutputDirectoryNotEmptyError(message)
