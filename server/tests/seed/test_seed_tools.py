"""The seed's Node tools run on the seed's data and produce valid values.

Each tool runs under the Node on the PATH in a test folder, with a stand-in for the two
SDK calls it makes; the connector's real runtime (WP5) is tested in the connector. Skipped
where Node is not installed.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import TYPE_CHECKING, Final

import pytest
from pydantic import TypeAdapter

from dmw.content.process.artifacts import ArtifactContent, ArtifactMediaType
from dmw.content.process.value_kinds import SourceSpan, TextUnit, ValueKind, value_problems
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.json_forms import compact_json_text
from tests.seed.seed_files import (
    SKOS,
    TERM_CARD_MODULE,
    TRIGGER_PHRASE,
    corpus_units,
    items_of,
    seed_file,
    term_cards,
)

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

FAKE_SDK: Final = """import { readFileSync, writeFileSync } from "node:fs";
export async function readRequest() { return JSON.parse(readFileSync("request.json", "utf8")); }
export async function writeResult(outputs) {
  writeFileSync("result.json", JSON.stringify(outputs));
}
"""
"""The two SDK calls the seed tools make, over plain files."""


def _run_tool(tool_file: str, request: object, folder: Path) -> dict[str, JsonValue]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is not installed")
    (folder / "dmw-tool-sdk.mjs").write_text(FAKE_SDK, encoding="utf-8")
    (folder / tool_file).write_bytes(seed_file(f"tools/{tool_file}"))
    (folder / "request.json").write_text(compact_json_text(request), encoding="utf-8")
    completed = subprocess.run(  # noqa: S603 - Node on a checked-in seed tool, in a test folder
        [node, tool_file], cwd=folder, capture_output=True, text=True, check=False, timeout=60
    )
    assert completed.returncode == 0, completed.stderr
    result: dict[str, JsonValue] = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    return result


def _artifact_value(relative: str) -> JsonValue:
    """An artifact as an `item` value: its content as the API shows it."""
    content = json.loads(seed_file(relative))
    item_id = content.pop("item_id")
    content.pop("format")
    return {
        "ref": f"{item_id}@{'1' * 40}",
        "kind": "artifact",
        "content": {**content, "kind": "artifact"},
    }


def _object(value: JsonValue) -> dict[str, JsonValue]:
    assert isinstance(value, dict)
    return value


def _triggers(value: JsonValue) -> list[str]:
    assert isinstance(value, list)
    return [str(_object(entry)["trigger"]) for entry in value]


def test_expand_abbreviations_writes_out_the_corpus_and_maps_back(tmp_path: Path) -> None:
    units = corpus_units()
    request = {
        "inputs": {
            "units": units,
            "table": _artifact_value("artifacts/register-abbreviations.json"),
        },
        "parameters": {},
    }

    result = _run_tool("expand_abbreviations.mjs", request, tmp_path)["expanded"]

    expanded = TypeAdapter(tuple[TextUnit, ...]).validate_python(result)
    first = expanded[0]
    original = str(_object(units[0])["text"])
    assert first.text.startswith("Ortwin Fabelmann clericus Nirgendensis diocesis\n")
    assert "provisionem de parrochialem ecclesiam s. Petri" in first.text
    assert first.source_map[0] == SourceSpan(start=0, end=17, original_start=0, original_end=17)
    assert first.source_map[-1].end == len(first.text)
    assert first.source_map[-1].original_end == len(original)
    replaced = next(
        span
        for span in first.source_map
        if span.end - span.start != span.original_end - span.original_start
    )
    assert original[replaced.original_start : replaced.original_end] == "cler."
    assert first.text[replaced.start : replaced.end] == "clericus"


def test_render_annotation_guideline_writes_a_guideline_for_every_label(tmp_path: Path) -> None:
    (label_list,) = items_of(ProjectItemKind.LABEL_LIST)
    label_list_content = json.loads(label_list.path.read_bytes())
    request = {
        "inputs": {
            "label_list": {
                "ref": str(label_list.version.reference),
                "kind": "label_list",
                "content": label_list_content,
            },
            "terms": list(term_cards()),
        },
        "parameters": {
            "title": "Annotation guideline",
            "language": "en",
            "trigger_property": TRIGGER_PHRASE,
            "example_property": f"{SKOS}example",
            "note_property": f"{SKOS}editorialNote",
            "snippet_words": 3,
            "include_term_iris": True,
        },
    }

    guideline = _object(
        _run_tool("render_annotation_guideline.mjs", request, tmp_path)["guideline"]
    )

    artifact = ArtifactContent.model_validate(guideline["content"])
    assert guideline["kind"] == "artifact"
    assert artifact.media_type is ArtifactMediaType.MARKDOWN
    assert artifact.derived_from == (str(label_list.version.reference), TERM_CARD_MODULE)
    text = str(artifact.content)
    missing = [
        label["key"] for label in label_list_content["labels"] if f"(`{label['key']}`)" not in text
    ]
    assert missing == []
    assert "## Category: Grant" in text
    assert (
        '* Text: **prov.** de par. eccl. …  \n  Annotation: `[Type: provision, Value: "prov."]`'
        in text
    )


def test_check_trigger_coverage_reports_the_triggers_the_corpus_lacks(tmp_path: Path) -> None:
    request = {
        "inputs": {"terms": list(term_cards()), "corpus": corpus_units()},
        "parameters": {"trigger_property": TRIGGER_PHRASE, "maximum_examples": 3},
    }

    report = _object(_run_tool("check_trigger_coverage.mjs", request, tmp_path)["report"])

    assert value_problems(ValueKind.CHECK_REPORT, report) == ()
    assert report["status"] == "failed"
    assert _triggers(report["misses"]) == ["rect."]
    assert "Nirg. dioc." in _triggers(report["found"])
