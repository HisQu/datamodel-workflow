"""The library's tools that need no model run on fictional inputs and produce valid values.

Each tool runs in a test folder with a stand-in for the SDK calls it makes: Node tools
under the Node on the PATH, Python tools under this interpreter (they declare no
dependencies). Scoped inputs arrive as the SDKs give them, a repeatable iterable with a
length that is not a list, so a tool that spreads or type-checks them fails here. The
connector's real runtimes are tested in the connector; the embedding tools need the
pinned model and are not run here.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.value_kinds import ValueKind, value_problems
from dmw.content.public.process import ArtifactContent
from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from pydantic import JsonValue

TOOLS: Final = Path(__file__).resolve().parents[2] / "seed" / "library" / "items" / "tools"

NODE_SDK: Final = """import { readFileSync, writeFileSync } from "node:fs";
const request = JSON.parse(readFileSync("request.json", "utf8"));
function scoped(value) {
  if (value?.scoped !== true) return value;
  return { length: value.units.length, *[Symbol.iterator]() { yield* value.units; } };
}
export function readRequest() {
  const inputs = Object.fromEntries(Object.entries(request.inputs).map(([k, v]) => [k, scoped(v)]));
  return { tool: request.tool, parameters: request.parameters, inputs, workspace: null };
}
export function scopeDigest(name) {
  return request.inputs[name]?.scoped === true ? request.inputs[name].digest : null;
}
export function writeResult(outputs) { writeFileSync("result.json", JSON.stringify(outputs)); }
"""

PYTHON_SDK: Final = """import json
from pathlib import Path

_REQUEST = json.loads(Path("request.json").read_text(encoding="utf-8"))


class _Scoped:
    def __init__(self, value):
        self._units = value["units"]

    def __len__(self):
        return len(self._units)

    def __iter__(self):
        return iter(self._units)


def read_request():
    inputs = {
        name: _Scoped(value) if isinstance(value, dict) and value.get("scoped") else value
        for name, value in _REQUEST["inputs"].items()
    }
    parameters = _REQUEST["parameters"]
    return {"tool": "test", "parameters": parameters, "inputs": inputs, "workspace": None}


def write_result(outputs):
    Path("result.json").write_text(json.dumps(outputs), encoding="utf-8")
"""

TRIGGER: Final = "https://example.org/fictional#trigger"


def _unit(reference: str, text: str) -> dict[str, JsonValue]:
    digest = hashlib.sha256(text.encode()).hexdigest()
    return {"unit": reference, "text": text, "text_sha256": f"sha256:{digest}", "source_map": []}


def _scoped(units: list[dict[str, JsonValue]]) -> dict[str, JsonValue]:
    return {"scoped": True, "digest": "sha256:" + "a" * 64, "units": list(units)}


def _run(tool_file: str, request: object, folder: Path) -> dict[str, JsonValue]:
    (folder / tool_file).write_bytes((TOOLS / tool_file).read_bytes())
    (folder / "request.json").write_text(compact_json_text(request), encoding="utf-8")
    if tool_file.endswith(".mjs"):
        node = shutil.which("node")
        if node is None:
            pytest.skip("Node is not installed")
        (folder / "dmw-tool-sdk.mjs").write_text(NODE_SDK, encoding="utf-8")
        command = [node, tool_file]
    else:
        (folder / "dmw_tool_sdk.py").write_text(PYTHON_SDK, encoding="utf-8")
        command = [sys.executable, tool_file]
    completed = subprocess.run(  # noqa: S603 - a checked-in seed tool, in a test folder
        command, cwd=folder, capture_output=True, text=True, check=False, timeout=60
    )
    assert completed.returncode == 0, completed.stderr
    result: dict[str, JsonValue] = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    return result


def test_trigger_coverage_reads_a_scoped_corpus_once_and_links_the_misses(tmp_path: Path) -> None:
    corpus = [
        _unit("doc-a@1", "Petrus de nova prov. de can. eccl. s. Martini"),
        _unit("doc-b@1", "Johannes presbiter disp. sup. def. nat."),
    ]
    terms = [
        {
            "iri": "https://example.org/fictional#Provision",
            "annotations": {TRIGGER: ["prov.", "nova prov."]},
        },
        {"iri": "https://example.org/fictional#Priest", "annotations": {TRIGGER: ["presb"]}},
        {
            "iri": "https://example.org/fictional#Absence",
            "annotations": {TRIGGER: ["rect.", "abs."]},
        },
    ]
    properties = {"content": {"content": {"roles": {"trigger": [TRIGGER]}}}}
    request = {
        "inputs": {"corpus": _scoped(corpus), "terms": terms, "properties": properties},
        "parameters": {"maximum_examples": 3},
    }

    outputs = _run("check-trigger-coverage.mjs", request, tmp_path)

    assert value_problems(ValueKind.CHECK_REPORT, outputs["report"]) == ()
    assert value_problems(ValueKind.ITEM_REFS, outputs["misses"]) == ()
    report = outputs["report"]
    assert isinstance(report, dict)
    assert report["status"] == "failed"
    assert "2 text units read" in str(report["summary"])
    assert "sha256:" + "a" * 64 in str(report["summary"])
    assert outputs["misses"] == [
        {
            "ref": "https://example.org/fictional#Absence",
            "refers_to": "term",
            "label": "abs.",
            "score": 0,
        },
        {
            "ref": "https://example.org/fictional#Absence",
            "refers_to": "term",
            "label": "rect.",
            "score": 0,
        },
    ]


def test_merge_rankings_fuses_two_rankings_by_reciprocal_rank(tmp_path: Path) -> None:
    request = {
        "inputs": {
            "first": [{"ref": "x", "score": 0.9}, {"ref": "y", "score": 0.8}],
            "second": [{"ref": "y", "score": 12.0}, {"ref": "z", "score": 3.0}],
        },
        "parameters": {"depth": 100, "k": 60, "maximum_results": 100},
    }

    ranking = _run("merge-rankings.py", request, tmp_path)["ranking"]

    assert value_problems(ValueKind.ITEM_REFS, ranking) == ()
    assert isinstance(ranking, list)
    assert [entry["ref"] for entry in ranking if isinstance(entry, dict)] == ["y", "x", "z"]


@pytest.mark.parametrize("name", ["Fictional labels", "Fictional labels " + "x" * 160])
def test_rendered_guideline_has_a_description_that_passes_ps1(tmp_path: Path, name: str) -> None:
    """Spec: library PS-1 requires a nonempty description of at most 200 characters;
    the owner's repair brief requires it to identify the rendered label list/model.
    """
    request = {
        "inputs": {
            "label_list": {
                "ref": "0192f0e2-0000-7000-8000-000000000001@" + "1" * 40,
                "content": {"name": name, "description": "Fictional labels.", "labels": []},
            },
            "terms": [],
            "properties": {
                "ref": "0192f0e2-0000-7000-8000-000000000002@" + "2" * 40,
                "content": {"content": {"roles": {"trigger": []}}},
            },
        },
        "parameters": {"title": "Annotation guideline", "language": "en"},
    }

    guideline = _run("render-annotation-guideline.mjs", request, tmp_path)["guideline"]

    assert isinstance(guideline, dict)
    artifact = ArtifactContent.model_validate(guideline["content"])
    assert artifact.description is not None
    assert 1 <= len(artifact.description) <= 200
    assert "Fictional labels" in artifact.description
    assert "ontology" in artifact.description
