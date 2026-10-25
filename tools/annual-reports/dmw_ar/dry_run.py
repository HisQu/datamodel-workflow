"""Command line: check a conversion against the server's own import code, without a server.

    uv run --project ../../server python -m dmw_ar.dry_run --conversion-directory <output>

Imports the server's functions directly and runs, for each report's import (one upsert
per report, ingestion IN-7), what the import route runs before it writes anything: the
JSON Lines parser with its limits (`parse_json_lines`), the segmentation model with its
limits, and the segmenter. Then:

- **Fallback:** the server's segmenter, with `segmentation.json`, must cut every document
  exactly into its `fallback_segments`.
- **Pre-split:** every `segments` tree must pass the checks ingestion IN-5 proposes for
  the server (M2-B1): the root spans the whole text; children lie inside their parent,
  in order, without overlap; no empty spans; type names `[a-z][a-z0-9_]{0,62}`; only a
  leading child has no ordinal; ordinals count 1, 2, … per type among siblings; depth
  within `maximum_segment_depth`.
- Keys are unique across reports.

Imports no PDF code, so it runs in the server's environment.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.corpus.import_input import ImportLimits, parse_json_lines
from dmw.content.corpus.segmenter import prepare_segmentation, segment_text
from dmw.content.domain.segmentation import SegmentationLimits, check_segmentation_limits
from dmw.content.public.corpus import SegmentationConfiguration
from dmw.kernel.config import load_settings
from dmw.kernel.errors import DmwError

from dmw_ar.conversion_output import ConversionOutputError, open_conversion
from dmw_ar.process_memory import peak_resident_bytes

if TYPE_CHECKING:
    from dmw.content.corpus.segmenter import PreparedSegmentation
    from dmw.content.public.corpus import Segment
    from dmw.kernel.config import ContentSettings

    from dmw_ar.conversion_output import ConversionOutput, ReportOutput

_REPORTED_PROBLEMS_MAXIMUM: Final = 20
_TYPE_NAME: Final = re.compile(r"^[a-z][a-z0-9_]{0,62}$")

type _Tree = dict[str, object]


@dataclass(slots=True)
class ReportCheck:
    report_id: str
    documents: int = 0
    characters: int = 0
    import_bytes: int = 0
    seconds: float = 0.0
    rejected: dict[str, object] | None = None


@dataclass(slots=True)
class DryRunReport:
    reports: list[ReportCheck] = field(default_factory=list)
    fallback_mismatches: list[str] = field(default_factory=list)
    fallback_mismatch_count: int = 0
    pre_split_problems: list[str] = field(default_factory=list)
    pre_split_problem_count: int = 0
    segments_checked: Counter[str] = field(default_factory=Counter)
    duplicate_keys: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not (
            any(report.rejected for report in self.reports)
            or self.fallback_mismatch_count
            or self.pre_split_problem_count
            or self.duplicate_keys
        )


@dataclass(frozen=True, slots=True)
class _ServerChecks:
    """The server's import limits and prepared segmentation, as its import route uses them."""

    segmentation: PreparedSegmentation
    limits: ImportLimits
    maximum_depth: int


def dry_run(conversion: ConversionOutput, content: ContentSettings) -> DryRunReport:
    segmentation = SegmentationConfiguration.model_validate_json(conversion.segmentation_text)
    check_segmentation_limits(
        segmentation,
        SegmentationLimits(
            maximum_segment_depth=content.maximum_segment_depth,
            maximum_boundary_pattern_length=content.maximum_boundary_pattern_length,
        ),
    )
    server = _ServerChecks(
        segmentation=prepare_segmentation(segmentation),
        limits=ImportLimits(
            maximum_import_bytes=content.maximum_import_bytes,
            maximum_documents_per_import=content.maximum_documents_per_import,
            maximum_document_characters=content.maximum_document_characters,
        ),
        maximum_depth=content.maximum_segment_depth,
    )
    report = DryRunReport()
    seen_keys: set[str] = set()
    for output in conversion.reports:
        report.reports.append(_check_report(output, server, report, seen_keys))
    return report


def _check_report(
    output: ReportOutput, server: _ServerChecks, report: DryRunReport, seen_keys: set[str]
) -> ReportCheck:
    started = time.perf_counter()
    check = ReportCheck(output.report_id)
    content = output.documents.path.read_bytes()
    check.import_bytes = len(content)
    try:
        records = parse_json_lines(content, server.limits)
    except DmwError as error:
        check.rejected = {"code": error.code.value, "details": error.details}
        check.seconds = round(time.perf_counter() - started, 2)
        return check
    for record, segments_line in zip(records, output.segments.lines(), strict=True):
        expected = json.loads(segments_line)
        check.documents += 1
        check.characters += len(record.text)
        if record.key in seen_keys:
            report.duplicate_keys.append(record.key)
        seen_keys.add(record.key)
        if expected["key"] != record.key:
            _note(report, "fallback", f"{record.key}: its segments are out of step")
            continue
        actual = _tree(segment_text(record.text, server.segmentation))
        if actual != expected["fallback_segments"]:
            difference = _first_difference(actual, expected["fallback_segments"])
            _note(report, "fallback", f"{record.key}: {difference}")
        problems = _pre_split_problems(expected["segments"], len(record.text), server.maximum_depth)
        for problem in problems:
            _note(report, "pre_split", f"{record.key}: {problem}")
        report.segments_checked.update(_types(expected["segments"]))
    check.seconds = round(time.perf_counter() - started, 2)
    return check


def _note(report: DryRunReport, kind: str, problem: str) -> None:
    if kind == "fallback":
        report.fallback_mismatch_count += 1
        if len(report.fallback_mismatches) < _REPORTED_PROBLEMS_MAXIMUM:
            report.fallback_mismatches.append(problem)
    else:
        report.pre_split_problem_count += 1
        if len(report.pre_split_problems) < _REPORTED_PROBLEMS_MAXIMUM:
            report.pre_split_problems.append(problem)


def _tree(segment: Segment) -> _Tree:
    """The server's segment in the converter's JSON form."""
    return {
        "children": [_tree(child) for child in segment.children],
        "end": segment.end,
        "ordinal": segment.ordinal,
        "start": segment.start,
        "type": segment.segment_type,
    }


def _first_difference(actual: object, expected: object, path: str = "") -> str:
    if isinstance(actual, dict) and isinstance(expected, dict):
        for name in ("type", "ordinal", "start", "end"):
            if actual.get(name) != expected.get(name):
                return (
                    f"at {path or 'root'}: server {name}={actual.get(name)} != {expected.get(name)}"
                )
        children, wanted = actual.get("children"), expected.get("children")
        if isinstance(children, list) and isinstance(wanted, list):
            for index, (child, want) in enumerate(zip(children, wanted, strict=False)):
                if child != want:
                    return _first_difference(child, want, f"{path}/{index}")
            return (
                f"at {path or 'root'}: server has {len(children)} children, expected {len(wanted)}"
            )
    return f"at {path or 'root'}: differs"


def _pre_split_problems(tree: _Tree, length: int, maximum_depth: int) -> list[str]:
    problems: list[str] = []
    if (tree.get("start"), tree.get("end")) != (0, length):
        problems.append("the root does not span the whole text")
    _check_node(tree, "root", 1, maximum_depth, problems)
    return problems


def _check_node(
    node: _Tree, path: str, depth: int, maximum_depth: int, problems: list[str]
) -> None:
    start, end, kind = node.get("start"), node.get("end"), node.get("type")
    if not isinstance(start, int) or not isinstance(end, int) or start >= end:
        problems.append(f"{path}: empty or invalid span")
        return
    if not isinstance(kind, str) or not _TYPE_NAME.match(kind):
        problems.append(f"{path}: invalid type name {kind!r}")
    if depth > maximum_depth:
        problems.append(f"{path}: deeper than {maximum_depth}")
    children = node.get("children")
    if not isinstance(children, list):
        problems.append(f"{path}: children missing")
        return
    previous_end = start
    ordinals: Counter[str] = Counter()
    for index, child in enumerate(children):
        if not isinstance(child, dict):
            problems.append(f"{path}/{index}: not a segment")
            continue
        child_path = f"{path}/{index}"
        child_start, child_end = child.get("start"), child.get("end")
        if not isinstance(child_start, int) or not isinstance(child_end, int):
            problems.append(f"{child_path}: invalid span")
            continue
        if child_start < previous_end or child_end > end:
            problems.append(f"{child_path}: outside its parent or overlapping its sibling")
        previous_end = child_end
        ordinal, child_type = child.get("ordinal"), str(child.get("type"))
        if ordinal is None:
            if index != 0:
                problems.append(f"{child_path}: only a leading child may lack an ordinal")
        else:
            ordinals[child_type] += 1
            if ordinal != ordinals[child_type]:
                problems.append(f"{child_path}: ordinal {ordinal}, expected {ordinals[child_type]}")
        _check_node(child, child_path, depth + 1, maximum_depth, problems)


def _types(tree: _Tree) -> Counter[str]:
    counts: Counter[str] = Counter([str(tree.get("type"))])
    children = tree.get("children")
    if isinstance(children, list):
        for child in children:
            if isinstance(child, dict):
                counts.update(_types(child))
    return counts


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a conversion against the server code.")
    parser.add_argument("--conversion-directory", type=Path, required=True)
    parser.add_argument(
        "--server-configuration",
        type=Path,
        default=None,
        help="The server's local TOML file, if it changes the content limits.",
    )
    parsed = parser.parse_args(arguments)
    started = time.perf_counter()
    try:
        conversion = open_conversion(parsed.conversion_directory)
    except ConversionOutputError as error:
        sys.stderr.write(f"error: {error}\n")
        return 1
    content = load_settings(local_configuration_file=parsed.server_configuration).content
    report = dry_run(conversion, content)
    summary = {
        "duplicate_keys": report.duplicate_keys[:_REPORTED_PROBLEMS_MAXIMUM],
        "fallback_mismatch_count": report.fallback_mismatch_count,
        "fallback_mismatches": report.fallback_mismatches,
        "passed": report.passed,
        "peak_resident_mebibytes": round(peak_resident_bytes() / 2**20, 1),
        "pre_split_problem_count": report.pre_split_problem_count,
        "pre_split_problems": report.pre_split_problems,
        "reports": [
            {
                "characters": check.characters,
                "documents": check.documents,
                "id": check.report_id,
                "import_bytes": check.import_bytes,
                "rejected": check.rejected,
                "seconds": check.seconds,
            }
            for check in report.reports
        ],
        "seconds": round(time.perf_counter() - started, 2),
        "segments_checked": dict(sorted(report.segments_checked.items())),
    }
    sys.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2, default=str) + "\n")
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
