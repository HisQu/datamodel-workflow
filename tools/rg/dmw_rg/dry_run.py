"""Command line: check a conversion against the server's own import code, without a server.

    uv run --project ../../server python -m dmw_rg.dry_run --conversion-directory <output>

Imports the server's functions directly and runs, for every upload chunk, what the import
route runs before it writes anything: the JSON Lines parser with its limits
(`parse_json_lines`), the segmentation model with its limits, and the segmenter. Each
document's segments must equal the source's split (`segments/*.jsonl`) exactly. Keys must
also be unique across chunks, because the upload imports each chunk as an upsert.

`--sample N` checks N documents spread evenly over the whole corpus instead of all.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.corpus.import_input import ImportLimits, parse_json_lines
from dmw.content.corpus.segmenter import prepare_segmentation, segment_text
from dmw.content.domain.segmentation import SegmentationLimits, check_segmentation_limits
from dmw.content.public.corpus import SegmentationConfiguration
from dmw.kernel.config import load_settings
from dmw.kernel.errors import DmwError

from dmw_rg.conversion_output import (
    ChunkLimits,
    ConversionOutput,
    ConversionOutputError,
    chunk_documents,
    open_conversion,
)
from dmw_rg.process_memory import peak_resident_bytes

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.content.public.corpus import Segment
    from dmw.kernel.config import ContentSettings

_REPORTED_PROBLEMS_MAXIMUM: Final = 20


@dataclass(slots=True)
class DryRunReport:
    chunks: int = 0
    documents_checked: int = 0
    segments_checked: int = 0
    rejected_chunks: list[dict[str, object]] = field(default_factory=list)
    segment_mismatches: list[str] = field(default_factory=list)
    segment_mismatch_count: int = 0
    duplicate_keys: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not (self.rejected_chunks or self.segment_mismatch_count or self.duplicate_keys)


def dry_run(
    conversion: ConversionOutput,
    content_settings: ContentSettings,
    chunk_limits: ChunkLimits,
    *,
    sample_size: int | None,
) -> DryRunReport:
    """Run the server's import checks on every chunk the upload would send."""
    segmentation = SegmentationConfiguration.model_validate_json(conversion.segmentation_text)
    check_segmentation_limits(
        segmentation,
        SegmentationLimits(
            maximum_segment_depth=content_settings.maximum_segment_depth,
            maximum_boundary_pattern_length=content_settings.maximum_boundary_pattern_length,
        ),
    )
    prepared = prepare_segmentation(segmentation)
    import_limits = ImportLimits(
        maximum_import_bytes=content_settings.maximum_import_bytes,
        maximum_documents_per_import=content_settings.maximum_documents_per_import,
        maximum_document_characters=content_settings.maximum_document_characters,
    )
    report = DryRunReport()
    seen_keys: set[str] = set()
    pairs = _sampled(_document_and_segment_lines(conversion), conversion, sample_size)
    for chunk in chunk_documents(pairs, chunk_limits, line_of=_document_line):
        report.chunks += 1
        try:
            records = parse_json_lines(b"".join(line for line, _ in chunk), import_limits)
        except DmwError as error:
            report.rejected_chunks.append(
                {"chunk": report.chunks, "code": error.code.value, "details": error.details}
            )
            continue
        for record, (_, expected_line) in zip(records, chunk, strict=True):
            report.documents_checked += 1
            if record.key in seen_keys:
                report.duplicate_keys.append(record.key)
            seen_keys.add(record.key)
            root = segment_text(record.text, prepared)
            report.segments_checked += 1 + len(root.children)
            problem = _segment_problem(record.key, record.text, root, expected_line)
            if problem is not None:
                report.segment_mismatch_count += 1
                if len(report.segment_mismatches) < _REPORTED_PROBLEMS_MAXIMUM:
                    report.segment_mismatches.append(problem)
    return report


def _segment_problem(key: str, text: str, root: Segment, expected_line: bytes) -> str | None:
    expected = json.loads(expected_line)
    if expected["key"] != key:
        return f"{key}: its expected segments are out of step ({expected['key']})"
    actual = [
        {
            "type": child.segment_type,
            "ordinal": child.ordinal,
            "start": child.start,
            "end": child.end,
        }
        for child in root.children
    ]
    wanted = [
        {"type": s["type"], "ordinal": s["ordinal"], "start": s["start"], "end": s["end"]}
        for s in expected["segments"]
    ]
    if (root.start, root.end) != (0, len(text)) or any(child.children for child in root.children):
        return f"{key}: the server's segment tree has an unexpected shape"
    if actual != wanted:
        return f"{key}: server {actual} != source {wanted}"
    return None


type _LinePair = tuple[bytes, bytes]


def _document_and_segment_lines(conversion: ConversionOutput) -> Iterator[_LinePair]:
    for volume in conversion.volumes:
        yield from zip(volume.documents.lines(), volume.expected_segments.lines(), strict=True)


def _sampled(
    pairs: Iterator[_LinePair], conversion: ConversionOutput, sample_size: int | None
) -> Iterator[_LinePair]:
    """Every pair, or `sample_size` of them spread evenly from the first on."""
    if sample_size is None or sample_size >= conversion.document_count:
        yield from pairs
        return
    stride = conversion.document_count / sample_size
    next_index = 0.0
    taken = 0
    for index, pair in enumerate(pairs):
        if taken < sample_size and index >= next_index:
            yield pair
            taken += 1
            next_index += stride


def _document_line(pair: _LinePair) -> bytes:
    return pair[0]


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a conversion against the server code.")
    parser.add_argument("--conversion-directory", type=Path, required=True)
    parser.add_argument(
        "--server-configuration",
        type=Path,
        default=None,
        help="The server's local TOML file, if it changes the content limits.",
    )
    parser.add_argument("--sample", type=int, default=None, help="Check this many documents.")
    parser.add_argument(
        "--chunk-bytes", type=int, default=None, help="As the upload's; default the server limit."
    )
    parser.add_argument(
        "--chunk-documents",
        type=int,
        default=None,
        help="As the upload's; default the server limit.",
    )
    parsed = parser.parse_args(arguments)
    started = time.perf_counter()
    try:
        conversion = open_conversion(parsed.conversion_directory)
    except ConversionOutputError as error:
        sys.stderr.write(f"error: {error}\n")
        return 1
    content = load_settings(local_configuration_file=parsed.server_configuration).content
    limits = ChunkLimits(
        maximum_bytes=parsed.chunk_bytes or content.maximum_import_bytes,
        maximum_documents=parsed.chunk_documents or content.maximum_documents_per_import,
    )
    report = dry_run(conversion, content, limits, sample_size=parsed.sample)
    summary = {
        "chunk_limits": {"bytes": limits.maximum_bytes, "documents": limits.maximum_documents},
        "chunks": report.chunks,
        "documents_checked": report.documents_checked,
        "duplicate_keys": report.duplicate_keys[:_REPORTED_PROBLEMS_MAXIMUM],
        "passed": report.passed,
        "peak_resident_mebibytes": round(peak_resident_bytes() / 2**20, 1),
        "rejected_chunks": report.rejected_chunks,
        "seconds": round(time.perf_counter() - started, 2),
        "segment_mismatch_count": report.segment_mismatch_count,
        "segment_mismatches": report.segment_mismatches,
        "segments_checked": report.segments_checked,
    }
    sys.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2, default=str) + "\n")
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
