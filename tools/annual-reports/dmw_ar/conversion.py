"""Convert the reports of reports.toml into DMW import input, one report at a time.

    read (PdfReader) ─ lay out (layout/) ─ plan documents ─ text, segments, metadata

Memory holds one report's lines and blocks (a few megabytes), never more than one parsed
page. Output layout and byte rules: `output.py`. Times and memory go into the run report,
not the manifest, so the output stays byte-identical across runs.
"""

from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass, field
from importlib.metadata import version
from typing import TYPE_CHECKING, Final

from dmw_ar import CONVERTER_NAME, CONVERTER_VERSION
from dmw_ar.assembly.documents import plan_documents
from dmw_ar.assembly.metadata import DocumentPlace, document_metadata, report_metadata
from dmw_ar.assembly.outline_document import OUTLINE_KEY_SUFFIX, outline_document
from dmw_ar.assembly.outline_tree import build_outline_tree
from dmw_ar.assembly.segments import SEGMENTATION, document_segments
from dmw_ar.assembly.text_layout import lay_out_text
from dmw_ar.findings import Finding, FindingCode
from dmw_ar.layout.pipeline import lay_out_report
from dmw_ar.output import (
    DOCUMENTS_DIRECTORY_NAME,
    FINDINGS_FILE_NAME,
    MANIFEST_FILE_NAME,
    MANIFEST_FORMAT,
    SEGMENTATION_FILE_NAME,
    SEGMENTS_DIRECTORY_NAME,
    TABLES_DIRECTORY_NAME,
    LineFileWriter,
    file_sha256,
    write_json_file,
)
from dmw_ar.process_memory import peak_resident_bytes

if TYPE_CHECKING:
    from collections.abc import Collection
    from pathlib import Path

    from dmw_ar.assembly.documents import DocumentPlan
    from dmw_ar.assembly.segments import SegmentNode
    from dmw_ar.output import JsonValue
    from dmw_ar.reading.model import ReportContent
    from dmw_ar.reading.port import PdfReader
    from dmw_ar.reports import ReportSource

PDF_LIBRARIES: Final = ("pdfplumber", "pdfminer.six")
TABLE_STRATEGY: Final = "layout"


class OutputDirectoryNotEmptyError(Exception):
    """The converter writes only into a new or empty directory, so it never mixes runs."""


@dataclass(slots=True)
class ConversionRun:
    manifest: dict[str, JsonValue]
    run_report: dict[str, JsonValue] = field(default_factory=dict)
    """Seconds and peak memory per report: not part of the deterministic output."""


def convert_reports(
    sources: Collection[ReportSource],
    pdf_directory: Path,
    output_directory: Path,
    reader: PdfReader,
) -> ConversionRun:
    """Convert each report from `<report id>.pdf` in `pdf_directory`."""
    return convert_report_files(
        [(source, pdf_directory / source.file_name) for source in sources],
        output_directory,
        reader,
    )


def convert_report_files(
    reports: Collection[tuple[ReportSource, Path]],
    output_directory: Path,
    reader: PdfReader,
) -> ConversionRun:
    """Convert each report from the PDF file given with it."""
    if output_directory.exists() and any(output_directory.iterdir()):
        message = f"{output_directory} is not empty; remove it or name a new directory."
        raise OutputDirectoryNotEmptyError(message)
    output_directory.mkdir(parents=True, exist_ok=True)
    segmentation_file = write_json_file(output_directory, SEGMENTATION_FILE_NAME, SEGMENTATION)
    report_values: list[JsonValue] = []
    totals: Counter[str] = Counter()
    run_report: dict[str, JsonValue] = {}
    with LineFileWriter(output_directory, FINDINGS_FILE_NAME) as findings_writer:
        for source, path in reports:
            started = time.perf_counter()
            findings, report_value = _convert_report(source, path, output_directory, reader)
            for finding in findings:
                findings_writer.write_record(finding.as_json_value())
            severities = Counter(finding.severity.value for finding in findings)
            report_value["findings_by_severity"] = dict(sorted(severities.items()))
            report_value["findings_by_code"] = dict(
                sorted(Counter(finding.code.value for finding in findings).items())
            )
            report_values.append(report_value)
            counts = report_value.get("counts")
            if isinstance(counts, dict):
                totals.update({name: n for name, n in counts.items() if isinstance(n, int)})
            totals.update({f"findings_{name}": n for name, n in severities.items()})
            run_report[source.id] = {
                "peak_resident_mebibytes_so_far": round(peak_resident_bytes() / 2**20, 1),
                "seconds": round(time.perf_counter() - started, 2),
            }
        findings_file = findings_writer.close()
    manifest: dict[str, JsonValue] = {
        "converter": {"name": CONVERTER_NAME, "version": CONVERTER_VERSION},
        "counts": dict(sorted(totals.items())),
        "findings": findings_file.as_json_value(),
        "format": MANIFEST_FORMAT,
        "pdf_libraries": {library: version(library) for library in PDF_LIBRARIES},
        "reports": report_values,
        "segmentation": segmentation_file.as_json_value(),
    }
    write_json_file(output_directory, MANIFEST_FILE_NAME, manifest)
    return ConversionRun(manifest, run_report)


def _convert_report(
    source: ReportSource, path: Path, output_directory: Path, reader: PdfReader
) -> tuple[list[Finding], dict[str, JsonValue]]:
    report_value: dict[str, JsonValue] = {"id": source.id, "source": _source_value(source)}
    if not path.is_file():
        detail: dict[str, JsonValue] = {"file": source.file_name}
        return [Finding(FindingCode.SOURCE_MISSING, source.id, detail=detail)], report_value
    actual_sha256 = file_sha256(path)
    if actual_sha256 != source.sha256:
        detail = {"pinned": source.sha256, "actual": actual_sha256}
        return [Finding(FindingCode.SOURCE_HASH_MISMATCH, source.id, detail=detail)], report_value
    try:
        content = reader.read(path)
    except Exception as error:  # noqa: BLE001 - any parser failure leaves this report out
        detail = {"reason": f"{type(error).__name__}: {error}"[:300]}
        return [Finding(FindingCode.SOURCE_UNREADABLE, source.id, detail=detail)], report_value
    report_value["source"] = {**_source_value(source), "pages": content.page_count}
    return _assemble_report(source, content, output_directory, report_value)


def _assemble_report(
    source: ReportSource,
    content: ReportContent,
    output_directory: Path,
    report_value: dict[str, JsonValue],
) -> tuple[list[Finding], dict[str, JsonValue]]:
    laid_out_report = lay_out_report(source, content)
    findings = laid_out_report.findings
    labels = laid_out_report.printed_labels
    tree = build_outline_tree(content.outline)
    plan = plan_documents(laid_out_report.blocks, tree, source)
    findings.extend(_plan_findings(source.id, plan))
    segment_counts: Counter[str] = Counter()
    characters = 0
    files: dict[str, JsonValue] = {}
    with (
        LineFileWriter(
            output_directory, f"{DOCUMENTS_DIRECTORY_NAME}/{source.id}.jsonl"
        ) as documents,
        LineFileWriter(
            output_directory, f"{SEGMENTS_DIRECTORY_NAME}/{source.id}.jsonl"
        ) as segments,
        LineFileWriter(output_directory, f"{TABLES_DIRECTORY_NAME}/{source.id}.jsonl") as tables,
    ):
        outline = outline_document(source, tree, plan, labels)
        outline_key = f"{source.id}/{OUTLINE_KEY_SUFFIX}"
        outline_metadata = {
            **report_metadata(source),
            "outline_path": OUTLINE_KEY_SUFFIX,
            "pages": "[]",
            "part": "",
            "part_type": "other",
            "pdf_pages": "",
            "printed_pages": "",
            "section": "",
        }
        documents.write_record(
            {"key": outline_key, "metadata": outline_metadata, "text": outline.text}
        )
        segments.write_record(_segments_record(outline_key, outline.pre_split, outline.fallback))
        for planned in plan.documents:
            key = f"{source.id}/{planned.outline_path}"
            title = planned.blocks[0]
            laid_out = lay_out_text(planned.blocks, title.heading_level or 1)
            cut = document_segments(laid_out)
            ancestors = [] if planned.node is None else tree.ancestors(planned.node.order)
            place = DocumentPlace(
                part=ancestors[-1].title if ancestors else "",
                part_type=source.part_type_of([node.title for node in ancestors]),
                section=planned.node.title if planned.node is not None else source.title,
                outline_path=planned.outline_path,
            )
            metadata = document_metadata(source, laid_out, labels, place)
            documents.write_record({"key": key, "metadata": metadata, "text": laid_out.text})
            segments.write_record(_segments_record(key, cut.pre_split, cut.fallback))
            for placed, table_path in cut.table_paths:
                table = placed.block.table
                if table is None:
                    continue
                tables.write_record(
                    {
                        "bbox": [round(value, 1) for value in table.bbox],
                        "caption": placed.block.lines[0].text if placed.block.caption else None,
                        "header_rows": table.header_rows,
                        "key": key,
                        "path": table_path,
                        "pdf_page": table.page_number,
                        "rows": [list(row) for row in table.rows],
                        "strategy": TABLE_STRATEGY,
                    }
                )
            characters += len(laid_out.text)
            segment_counts.update(node.segment_type for _, node in cut.pre_split.walk())
        files["documents"] = documents.close().as_json_value()
        files["segments"] = segments.close().as_json_value()
        files["tables"] = tables.close().as_json_value()
    report_value["counts"] = {
        **laid_out_report.counts,
        "characters": characters,
        "documents": len(plan.documents) + 1,
        "documents_excluded": len(plan.excluded),
        **{f"segments_{name}": count for name, count in sorted(segment_counts.items())},
    }
    report_value["files"] = files
    return findings, report_value


def _segments_record(
    key: str, pre_split: SegmentNode, fallback: SegmentNode
) -> dict[str, JsonValue]:
    return {
        "fallback_segments": fallback.as_json_value(),
        "key": key,
        "segments": pre_split.as_json_value(),
    }


def _plan_findings(report_id: str, plan: DocumentPlan) -> list[Finding]:
    findings = [
        Finding(
            FindingCode.SECTION_EXCLUDED,
            report_id,
            ()
            if excluded.first_page is None or excluded.last_page is None
            else tuple(range(excluded.first_page, excluded.last_page + 1)),
            {"title": excluded.node.title, "outline_path": excluded.node.path},
        )
        for excluded in plan.excluded
    ]
    findings.extend(
        Finding(
            FindingCode.DOCUMENT_SPLIT_FOR_SIZE,
            report_id,
            detail={"outline_path": node.path, "title": node.title, "characters": length},
        )
        for node, length in plan.split_for_size
    )
    findings.extend(
        Finding(
            FindingCode.DOCUMENT_OVER_SIZE_LIMIT,
            report_id,
            detail={"outline_path": path, "characters": length},
        )
        for path, length in plan.over_size_limit
    )
    return findings


def _source_value(source: ReportSource) -> dict[str, JsonValue]:
    return {
        "file": source.file_name,
        "official_url": source.official_url,
        "sha256": source.sha256,
        "url": source.url,
    }
