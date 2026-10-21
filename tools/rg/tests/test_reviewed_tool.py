"""The reviewed tool uses the connector's file protocol on fictional RG volumes."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw_rg import CONVERTER_VERSION
from dmw_rg.conversion import convert_corpus
from dmw_rg.conversion_output import open_conversion
from tests.conftest import FIXTURE_SOURCE_DIRECTORY

if TYPE_CHECKING:
    from dmw_rg.output import JsonValue

TOOL_DIRECTORY: Final = Path(__file__).resolve().parents[1]
COMMIT: Final = "a" * 40
PYTHON_SDK: Final = '''"""Stand-in for the connector's request and output file protocol."""
import json
from pathlib import Path

RUN_FOLDER = Path(__file__).parent
OUTPUT_DIRECTORY = RUN_FOLDER / "out"


def read_request():
    request = json.loads((RUN_FOLDER / "request.json").read_text(encoding="utf-8"))
    assert request["format"] == "dmw-tool-io/1"
    return {
        "tool": request["tool"],
        "parameters": request["parameters"],
        "inputs": {name: entry["value"] for name, entry in request["inputs"].items()},
        "workspace": request["workspace"],
    }


def output_folder(name):
    folder = OUTPUT_DIRECTORY / name
    folder.mkdir(exist_ok=True)
    return folder


def file_reference(path):
    return {"file": path.resolve().relative_to(OUTPUT_DIRECTORY.resolve()).as_posix()}


def write_result(outputs):
    result = {"format": "dmw-tool-io/1", "outputs": outputs}
    (OUTPUT_DIRECTORY / "result.json").write_text(json.dumps(result), encoding="utf-8")
'''


def _descriptor(directory: Path) -> dict[str, JsonValue]:
    paths: list[JsonValue] = [
        path.relative_to(directory).as_posix()
        for path in sorted(directory.glob("rg_json/rg*.json"))
    ]
    return {
        "format": "dmw-local-source-version/1",
        "directory": str(directory),
        "source": f"fictional-rg@{COMMIT}",
        "commit": COMMIT,
        "paths": paths,
        "file_count": len(paths),
    }


def _run(value: JsonValue, folder: Path) -> subprocess.CompletedProcess[str]:
    folder.mkdir()
    (folder / "out").mkdir()
    shutil.copyfile(TOOL_DIRECTORY / "reviewed-tool.py", folder / "reviewed-tool.py")
    (folder / "dmw_tool_sdk.py").write_text(PYTHON_SDK, encoding="utf-8")
    request = {
        "format": "dmw-tool-io/1",
        "tool": "convert_rg_source",
        "parameters": {},
        "inputs": {"source": {"value": value}},
        "workspace": None,
    }
    (folder / "request.json").write_text(json.dumps(request), encoding="utf-8")
    return subprocess.run(  # noqa: S603 - checked-in tool and fictional test input
        [sys.executable, str(folder / "reviewed-tool.py")],
        cwd=folder,
        env=os.environ | {"PYTHONPATH": str(TOOL_DIRECTORY)},
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


@pytest.mark.parametrize("with_errors", [False, True])
def test_documents_and_report_match_the_converter(tmp_path: Path, *, with_errors: bool) -> None:
    source = tmp_path / "source"
    shutil.copytree(FIXTURE_SOURCE_DIRECTORY, source / "rg_json")
    if with_errors:
        (source / "rg_json" / "rg3.json").write_text('{"10300001": null}', encoding="utf-8")
    expected_directory = tmp_path / "expected"
    manifest = convert_corpus(source / "rg_json", expected_directory)
    expected = open_conversion(expected_directory)
    run_folder = tmp_path / "run"

    completed = _run(_descriptor(source), run_folder)

    assert completed.returncode == 0, completed.stderr
    result: dict[str, JsonValue] = json.loads((run_folder / "out" / "result.json").read_bytes())
    assert result["format"] == "dmw-tool-io/1"
    outputs = result["outputs"]
    assert isinstance(outputs, dict)
    assert outputs["corpus"] == {
        "documents": {"file": "corpus/documents.jsonl"},
        "document_count": expected.document_count,
        "segmentation": None,
    }
    documents = run_folder / "out" / "corpus" / "documents.jsonl"
    assert documents.read_bytes() == b"".join(
        volume.documents.path.read_bytes() for volume in expected.volumes
    )
    assert b"\r\n" not in documents.read_bytes()
    assert list(documents.parent.iterdir()) == [documents]
    report = outputs["report"]
    assert isinstance(report, str)
    assert report.splitlines()[0] == (
        "Conversion completed with error findings; curator review required."
        if with_errors
        else "Conversion completed without error findings."
    )
    assert f"Converter version: {CONVERTER_VERSION}" in report
    assert f"Source commit: {COMMIT}" in report
    assert f"Documents: {expected.document_count}" in report
    for volume in expected.volumes:
        assert f"  {volume.name}: {volume.documents.line_count}" in report
    counts = manifest["counts"]
    assert isinstance(counts, dict)
    severities = counts["findings_by_severity"]
    codes = counts["findings_by_code"]
    assert isinstance(severities, dict)
    assert isinstance(codes, dict)
    for severity in ("error", "warning", "info"):
        assert f"  {severity}: {severities.get(severity, 0)}" in report
    for code, count in codes.items():
        assert f"  {code}: {count}" in report
    if with_errors:
        assert "  error: 1" in report
        assert "  invalid_entry_structure: 1" in report
    for line in documents.read_bytes().splitlines():
        document: dict[str, JsonValue] = json.loads(line)
        text = document["text"]
        assert isinstance(text, str)
        assert text not in report


def test_missing_rg_json_stops_with_a_clear_message(tmp_path: Path) -> None:
    completed = _run(_descriptor(tmp_path), tmp_path / "run")

    assert completed.returncode != 0
    assert "Source directory has no rg_json directory" in completed.stderr
    assert "Traceback" not in completed.stderr
    assert not (tmp_path / "run" / "out" / "result.json").exists()


@pytest.mark.parametrize("value", [None, "source", {"format": "dmw-local-source/1"}])
def test_wrong_descriptor_format_is_refused(tmp_path: Path, value: JsonValue) -> None:
    completed = _run(value, tmp_path / "run")

    assert completed.returncode != 0
    assert "Source must be a dmw-local-source-version/1 descriptor" in completed.stderr
    assert "Traceback" not in completed.stderr


@pytest.mark.parametrize("directory", ["relative", "missing", "file"])
def test_invalid_source_directory_is_refused(tmp_path: Path, directory: str) -> None:
    descriptor = _descriptor(tmp_path)
    path = tmp_path / directory
    if directory == "file":
        path.write_text("fictional", encoding="utf-8")
    descriptor["directory"] = directory if directory == "relative" else str(path)

    completed = _run(descriptor, tmp_path / "run")

    assert completed.returncode != 0
    assert "Source directory" in completed.stderr
    assert "Traceback" not in completed.stderr


@pytest.mark.parametrize("malformed", [False, True])
def test_source_error_stops_with_a_clear_message(tmp_path: Path, *, malformed: bool) -> None:
    source = tmp_path / "rg_json"
    source.mkdir()
    if malformed:
        (source / "rg1.json").write_text("{", encoding="utf-8")

    completed = _run(_descriptor(tmp_path), tmp_path / "run")

    assert completed.returncode != 0
    assert "RG source conversion stopped:" in completed.stderr
    assert ("rg1.json" if malformed else "No RG volume files") in completed.stderr
    assert "Traceback" not in completed.stderr
    assert not (tmp_path / "run" / "out" / "result.json").exists()
