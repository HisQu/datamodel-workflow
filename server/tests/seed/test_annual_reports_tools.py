"""The annual-reports seed's Node tools run on the fictional fixtures and produce valid
values.

`find_candidate_passages` keeps the passages of a Fabelwerk notes chapter that mention
glossary terms; MVP 1's `render_annotation_guideline`, unchanged, writes the intangibles
guideline from this project's label list and module. Each tool runs under the Node on the
PATH in a test folder, with a stand-in for the two SDK calls it makes; skipped where Node
is not installed.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import TYPE_CHECKING, Final

import pytest
from pydantic import TypeAdapter

from dmw.content.process.artifacts import ArtifactContent, ArtifactMediaType
from dmw.content.process.value_kinds import TextUnit
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.json_forms import compact_json_text
from tests.seed.annual_reports_files import (
    PREPARED_DIRECTORY,
    SCOPE_NOTE,
    STARTER_DIRECTORY,
    TERM_CARD_MODULE,
    TRIGGER_PHRASE,
    fixture_document,
    json_list,
    json_object,
    layer_file,
    layer_items,
    leaf_units,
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
NOTES_2025: Final = "fabelwerk-2025-de/3.4"


def _run_tool(tool_file: str, request: object, folder: Path) -> subprocess.CompletedProcess[str]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is not installed")
    (folder / "dmw-tool-sdk.mjs").write_text(FAKE_SDK, encoding="utf-8")
    (folder / tool_file).write_bytes(layer_file(STARTER_DIRECTORY, f"tools/{tool_file}"))
    (folder / "request.json").write_text(compact_json_text(request), encoding="utf-8")
    return subprocess.run(  # noqa: S603 - Node on a checked-in seed tool, in a test folder
        [node, tool_file], cwd=folder, capture_output=True, text=True, check=False, timeout=60
    )


def _result(tool_file: str, request: object, folder: Path) -> dict[str, JsonValue]:
    completed = _run_tool(tool_file, request, folder)
    assert completed.returncode == 0, completed.stderr
    return json_object(json.loads((folder / "result.json").read_text(encoding="utf-8")))


def _artifact_value(relative: str) -> JsonValue:
    """A prepared artifact as an `item` value: its content as the API shows it."""
    content = json.loads(layer_file(PREPARED_DIRECTORY, relative))
    item_id = content.pop("item_id")
    content.pop("format")
    return {
        "ref": f"{item_id}@{'1' * 40}",
        "kind": "artifact",
        "content": {**content, "kind": "artifact"},
    }


def _candidates_request(**parameters: int) -> dict[str, JsonValue]:
    chapter = fixture_document(NOTES_2025)
    chosen: dict[str, JsonValue] = {"minimum_hits": 1, "maximum_units": 80}
    chosen.update(parameters)
    return {
        "inputs": {
            "paragraphs": leaf_units(chapter, "paragraph"),
            "rows": leaf_units(chapter, "row"),
            "glossary": _artifact_value("artifacts/intangibles-glossary.json"),
        },
        "parameters": chosen,
    }


def _kept_paths(result: dict[str, JsonValue]) -> list[str]:
    units = TypeAdapter(tuple[TextUnit, ...]).validate_python(result["candidates"])
    return [unit.unit.removeprefix(f"{NOTES_2025}#") for unit in units]


def test_find_candidate_passages_keeps_the_passages_that_mention_glossary_terms(
    tmp_path: Path,
) -> None:
    request = _candidates_request()

    result = _result("find_candidate_passages.mjs", request, tmp_path)

    assert _kept_paths(result) == [
        "subsection.1/paragraph.2",
        "subsection.2/paragraph.2",
        "subsection.2/table.1/row.1",
        "subsection.2/table.1/row.2",
        "subsection.2/table.1/row.3",
        "subsection.2/table.1/row.4",
    ]
    inputs = json_object(request["inputs"])
    assert json_object(result)["candidates"] == [
        unit
        for unit in [*json_list(inputs["paragraphs"]), *json_list(inputs["rows"])]
        if json_object(unit)["unit"] in {f"{NOTES_2025}#{path}" for path in _kept_paths(result)}
    ]


def test_find_candidate_passages_keeps_the_most_mentions_within_the_limit(tmp_path: Path) -> None:
    strict = _result("find_candidate_passages.mjs", _candidates_request(minimum_hits=2), tmp_path)
    capped = _result("find_candidate_passages.mjs", _candidates_request(maximum_units=2), tmp_path)

    assert _kept_paths(strict) == ["subsection.2/paragraph.2"]
    assert _kept_paths(capped) == ["subsection.1/paragraph.2", "subsection.2/paragraph.2"]


def test_find_candidate_passages_refuses_an_artifact_that_is_no_glossary(tmp_path: Path) -> None:
    request = _candidates_request()
    json_object(request["inputs"])["glossary"] = _artifact_value(
        "artifacts/disclosure-checklist.json"
    )

    completed = _run_tool("find_candidate_passages.mjs", request, tmp_path)

    assert completed.returncode != 0
    assert "dmw-term-glossary/1" in completed.stderr


def test_the_reused_guideline_tool_writes_a_guideline_for_every_intangibles_label(
    tmp_path: Path,
) -> None:
    (label_list,) = [
        item for item in layer_items(PREPARED_DIRECTORY) if item.kind is ProjectItemKind.LABEL_LIST
    ]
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
            "example_property": "http://www.w3.org/2004/02/skos/core#example",
            "note_property": SCOPE_NOTE,
            "snippet_words": 3,
            "include_term_iris": True,
        },
    }

    guideline = json_object(
        _result("render_annotation_guideline.mjs", request, tmp_path)["guideline"]
    )

    artifact = ArtifactContent.model_validate(guideline["content"])
    assert artifact.media_type is ArtifactMediaType.MARKDOWN
    assert artifact.derived_from == (str(label_list.version.reference), TERM_CARD_MODULE)
    text = str(artifact.content)
    missing = [
        label["key"] for label in label_list_content["labels"] if f"(`{label['key']}`)" not in text
    ]
    assert missing == []
    assert "**Geschäfts- oder Firmenwert**" in text
