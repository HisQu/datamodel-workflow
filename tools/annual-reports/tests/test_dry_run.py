"""The conversion against the server's own import code: parser, limits and segmenter."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from dmw.kernel.config import load_settings

from dmw_ar.conversion_output import open_conversion
from dmw_ar.dry_run import dry_run
from dmw_ar.output import file_sha256, json_file_bytes, json_line_bytes
from tests.conftest import REPORT_ID, convert_fixture

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def test_the_server_accepts_the_documents_and_cuts_the_fallback_segments(
    converted_directory: Path,
) -> None:
    report = dry_run(
        open_conversion(converted_directory), load_settings(local_configuration_file=None).content
    )
    assert report.passed, report
    [check] = report.reports
    assert check.documents == 6
    assert report.segments_checked["table"] == 3
    assert report.segments_checked["header"] == 2
    assert report.segments_checked["item"] == 3
    assert report.segments_checked["footnote"] == 1
    assert report.segments_checked["aside"] == 1
    assert report.segments_checked["caption"] == 2
    assert report.segments_checked["entry"] == 9


def _tamper(directory: Path, change: Callable[[dict[str, object]], None]) -> None:
    """Change the first chapter's segments record, keeping the manifest consistent."""
    relative_path = f"segments/{REPORT_ID}.jsonl"
    path = directory / relative_path
    lines = path.read_bytes().splitlines(keepends=True)
    record = json.loads(lines[2])
    change(record)
    lines[2] = json_line_bytes(record)
    path.write_bytes(b"".join(lines))
    manifest_path = directory / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["reports"][0]["files"]["segments"]["sha256"] = file_sha256(path)
    manifest_path.write_bytes(json_file_bytes(manifest))


def test_a_fallback_segment_the_server_cuts_differently_is_reported(
    fixture_sources: tuple[Path, Path], tmp_path: Path
) -> None:
    convert_fixture(*fixture_sources, tmp_path / "out")

    def shift(record: dict[str, object]) -> None:
        fallback = record["fallback_segments"]
        assert isinstance(fallback, dict)
        fallback["children"][1]["end"] += 1

    _tamper(tmp_path / "out", shift)
    report = dry_run(
        open_conversion(tmp_path / "out"), load_settings(local_configuration_file=None).content
    )
    assert not report.passed
    assert report.fallback_mismatch_count == 1
    assert report.fallback_mismatches[0].startswith(f"{REPORT_ID}/1.1:")


def test_an_invalid_pre_split_tree_is_reported(
    fixture_sources: tuple[Path, Path], tmp_path: Path
) -> None:
    convert_fixture(*fixture_sources, tmp_path / "out")

    def overlap(record: dict[str, object]) -> None:
        tree = record["segments"]
        assert isinstance(tree, dict)
        tree["children"][1]["start"] = 0

    _tamper(tmp_path / "out", overlap)
    report = dry_run(
        open_conversion(tmp_path / "out"), load_settings(local_configuration_file=None).content
    )
    assert report.pre_split_problem_count >= 1
    assert "overlapping" in report.pre_split_problems[0]
