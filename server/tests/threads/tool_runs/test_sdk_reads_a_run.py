"""A tool reads its run through the server's SDK exactly as it read it through the connector's:
the same functions and the same values (tool-agnostic connector, design note §3.3). What changes
is where the SDK finds them: the server's `request.json` (`dmw-tool-request/2`) and the
connector's `run.json` (`dmw-run/1`), with frozen inputs staged as checked files. Each tool here
reports what the SDK gave it; the test names what the SDK must give."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from importlib import resources
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import ValueKind
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.threads.domain.tool_turn_entries import ToolRunPlan
from dmw.threads.protocol.run_files import RunFile, StagedFile, StagedFileSet, StagedWorkspaceFile
from dmw.threads.protocol.tool_turns import ToolModelUse, ToolValue
from dmw.threads.tool_runs.request_document import request_text

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

SDK: Final = resources.files("dmw.threads.tool_runs").joinpath("sdk")
SCOPE_DIGEST: Final = "sha256:" + "a" * 64
COMMIT: Final = "c" * 40
TEXTS: Final = ("Erster Eintrag.", "Zweiter Eintrag.")

PYTHON_TOOL: Final = """
from dmw_tool_sdk import (
    derived_data, input_file, model, model_folder, read_request, report_progress, scope_digest,
    scope_of, write_result,
)
request = read_request()
units = request["inputs"]["units"]
write_result({
    "tool": request["tool"],
    "parameters": request["parameters"],
    "inline": request["inputs"]["inline"],
    "units": [unit for unit in units],
    "again": len([unit for unit in units]),
    "length": len(units),
    "scope_digest": scope_digest("units"),
    "inline_digest": scope_digest("inline"),
    "scope": scope_of("units"),
    "version": request["inputs"]["version"],
    "document": request["inputs"]["document"],
    "document_text": input_file("document").read_text(encoding="utf-8"),
    "workspace": request["workspace"],
    "model": model(),
    "model_folder": str(model_folder()),
    "derived": derived_data("sha256:" + "d" * 64).is_dir(),
})
report_progress(2, 2)
"""

NODE_TOOL: Final = """
import fs from "node:fs";
import {
  derivedData, model, modelFolder, readRequest, reportProgress, scopeDigest, scopeOf, writeResult,
} from "./dmw-tool-sdk.mjs";
const request = readRequest();
const units = request.inputs.units;
writeResult({
  tool: request.tool,
  parameters: request.parameters,
  inline: request.inputs.inline,
  units: [...units],
  again: [...units].length,
  length: units.length,
  scope_digest: scopeDigest("units"),
  inline_digest: scopeDigest("inline"),
  scope: scopeOf("units"),
  version: request.inputs.version,
  document: request.inputs.document,
  document_text: fs.readFileSync(request.inputs.document.file, "utf8"),
  workspace: request.workspace,
  model: model(),
  model_folder: modelFolder(),
  derived: fs.statSync(derivedData("sha256:" + "d".repeat(64))).isDirectory(),
});
reportProgress(2, 2);
"""


def _sha256(data: bytes) -> str:
    return f"sha256:{hashlib.sha256(data).hexdigest()}"


def _value(kind: ValueKind, value: JsonValue) -> ToolValue:
    return ToolValue(kind=kind, value=value, digest=jcs_digest(value))


def _run_folder(folder: Path) -> dict[str, JsonValue]:
    """A run folder as the connector leaves it for the tool: the server's `request.json` from
    its own writer, the connector's `run.json` and listings in their protocol form, a staged
    scope and source version, and a workspace file's copy."""
    for part in ("out", "tmp", "derived", "models"):
        (folder / part).mkdir()
    listings = folder / "listings"
    listings.mkdir()
    unit_lines = []
    for index, text in enumerate(TEXTS):
        path = f"units/{index:08d}"
        data = text.encode()
        staged = folder / "inputs" / "units" / path
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(data)
        line = StagedFile(
            path=path,
            digest=_sha256(data),
            size_bytes=len(data),
            label={"unit": f"doc-{index}", "kind": "document"},
            file=str(staged),
        )
        unit_lines.append(compact_json_text(line.model_dump(mode="json")) + "\n")
    (listings / "units.jsonl").write_text("".join(unit_lines), encoding="utf-8")
    version_file = folder / "inputs" / "version" / "files" / "README.md"
    version_file.parent.mkdir(parents=True)
    version_file.write_text("# Fictional source\n", encoding="utf-8")
    (listings / "version.jsonl").write_text("", encoding="utf-8")
    document = folder / "inputs" / "document" / "letter.txt"
    document.parent.mkdir(parents=True)
    document.write_text("Ein Brief.", encoding="utf-8")
    scope: dict[str, JsonValue] = {
        "format": "dmw-source-scope/1",
        "scope": {"kind": "derived_records", "record_kind": "text"},
        "scope_digest": SCOPE_DIGEST,
        "unit_count": len(TEXTS),
    }
    version: dict[str, JsonValue] = {
        "format": "dmw-source-version/1",
        "source": f"01a153ae-35c1-736a-b530-cd87165cf9ec@{COMMIT}",
        "commit": COMMIT,
        "paths": ["README.md"],
        "selected_count": 1,
    }
    plan = ToolRunPlan(
        tool="reader@1",
        tool_name="reader",
        model_use=ToolModelUse.NONE,
        parameters={"case_sensitive": True},
        inputs={
            "inline": _value(ValueKind.TEXT, [1, 2]),
            "units": _value(ValueKind.TEXT_UNITS, scope),
            "version": _value(ValueKind.SOURCE_VERSION, version),
            "document": _value(ValueKind.WORKSPACE_FILE, {"path": "letters/letter.txt"}),
        },
        outputs={},
        limits=None,
        run_digest=jcs_digest({}),
    )
    workspace_file = StagedWorkspaceFile(
        path="letters/letter.txt", sha256=_sha256(b"Ein Brief."), size_bytes=10, file=str(document)
    )
    run = RunFile(
        format="dmw-run/1",
        run_folder=str(folder),
        output_folder=str(folder / "out"),
        temporary_folder=str(folder / "tmp"),
        progress_file=str(folder / "tmp" / "progress.json"),
        derived_data_folder=str(folder / "derived"),
        model_folder=str(folder / "models"),
        workspace=None,
        workspace_files={"document": workspace_file},
        file_sets={
            name: StagedFileSet(
                folder=str(folder / "inputs" / name),
                listing=str(listings / f"{name}.jsonl"),
                file_count=count,
            )
            for name, count in (("units", len(TEXTS)), ("version", 1))
        },
    )
    text = request_text(plan, file_set_inputs={"units", "version"})
    (folder / "request.json").write_text(text, encoding="utf-8")
    (folder / "run.json").write_text(run.model_dump_json(), encoding="utf-8")
    return {"scope": scope, "workspace_file": workspace_file.model_dump(mode="json")}


def _expected(folder: Path, staged: dict[str, JsonValue]) -> dict[str, JsonValue]:
    scope = staged["scope"]
    assert isinstance(scope, dict)
    return {
        "tool": {"name": "reader", "ref": "reader@1"},
        "parameters": {"case_sensitive": True},
        "inline": [1, 2],
        "units": [
            {
                "unit": f"doc-{index}",
                "text": text,
                "text_sha256": _sha256(text.encode()),
                "source_map": None,
            }
            for index, text in enumerate(TEXTS)
        ],
        "again": len(TEXTS),
        "length": len(TEXTS),
        "scope_digest": SCOPE_DIGEST,
        "inline_digest": None,
        "scope": scope["scope"],
        "version": {
            "format": "dmw-local-source-version/1",
            "directory": str(folder / "inputs" / "version" / "files"),
            "source": f"01a153ae-35c1-736a-b530-cd87165cf9ec@{COMMIT}",
            "commit": COMMIT,
            "paths": ["README.md"],
            "file_count": 1,
        },
        "document": staged["workspace_file"],
        "document_text": "Ein Brief.",
        "workspace": None,
        "model": None,
        "model_folder": str(folder / "models"),
        "derived": True,
    }


def _run(command: list[str], folder: Path) -> dict[str, JsonValue]:
    completed = subprocess.run(  # noqa: S603 - the test's own tool, in its own folder
        command,
        cwd=folder,
        env={**os.environ, "DMW_RUN_FOLDER": str(folder)},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr[-1500:]
    result = json.loads((folder / "out" / "result.json").read_text(encoding="utf-8"))
    assert result["format"] == "dmw-tool-io/1"
    progress = json.loads((folder / "tmp" / "progress.json").read_text(encoding="utf-8"))
    assert progress == {"done": 2, "total": 2}
    outputs: dict[str, JsonValue] = result["outputs"]
    return outputs


def test_a_python_tool_reads_its_run_through_the_sdk(tmp_path: Path) -> None:
    staged = _run_folder(tmp_path)
    (tmp_path / "dmw_tool_sdk.py").write_bytes(SDK.joinpath("dmw_tool_sdk.py").read_bytes())
    (tmp_path / "reader.py").write_text(PYTHON_TOOL, encoding="utf-8")
    assert _run([sys.executable, "reader.py"], tmp_path) == _expected(tmp_path, staged)


def test_a_node_tool_reads_its_run_through_the_sdk(tmp_path: Path) -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is not installed")
    staged = _run_folder(tmp_path)
    (tmp_path / "dmw-tool-sdk.mjs").write_bytes(SDK.joinpath("dmw-tool-sdk.mjs").read_bytes())
    (tmp_path / "reader.mjs").write_text(NODE_TOOL, encoding="utf-8")
    assert _run([node, "reader.mjs"], tmp_path) == _expected(tmp_path, staged)
