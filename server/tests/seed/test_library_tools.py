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
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.value_kinds import ValueKind, value_problems
from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import output_value_problems
from dmw.kernel.json_forms import compact_json_text
from tests.support import at, each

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


PERSONS: Final = "Which persons does the register name?"
"""A question the data model asks already, and a candidate that asks it again word for word."""
QUESTION_ITEM: Final = "0192f0e2-0000-7000-8000-0000000000"
"""The fictional questions' item IDs without their last two digits."""
ASKED: Final = f"{QUESTION_ITEM}31@{'1' * 40}"
"""The version of PERSONS the data model has."""


CHANGE_SET: Final = "fictional-change"
HEAD: Final = "4" * 40
"""The change set's head the tool was given; its staged edits apply there (G-C1)."""
COVERAGE_ITEM: Final = "0192f0e2-0000-7000-8000-000000000050"
"""Propose's coverage artifact (D4)."""
REMOVE_REPEAT: Final[JsonValue] = {
    "operation": "remove",
    "kind": "competency_question",
    "item_id": f"{QUESTION_ITEM}41",
}
"""The candidate that asks PERSONS again goes, so the data model's question keeps its ID."""


def _changed(suffix: str, change: str, version: str | None, question: str) -> dict[str, JsonValue]:
    """One question the change set changes, as a tool's `change_set` input carries it (G-C1):
    its item, how it changed, its version at the head (none once removed) and its content."""
    return {
        "item_id": f"{QUESTION_ITEM}{suffix}",
        "kind": "competency_question",
        "change": change,
        "ref": None if version is None else f"{QUESTION_ITEM}{suffix}@{version * 40}",
        "content": {
            "kind": "competency_question",
            "question": question,
            "sparql": None,
            "example_answer": None,
            "expected_result": None,
            "tags": [],
        },
    }


def _coverage_artifact(record: JsonValue) -> dict[str, JsonValue]:
    """Propose's coverage record as the artifact it adds to the change set (D4, §0)."""
    return {
        "item_id": COVERAGE_ITEM,
        "kind": "artifact",
        "change": "added",
        "ref": f"{COVERAGE_ITEM}@{'8' * 40}",
        "content": {
            "kind": "artifact",
            "name": "Question coverage",
            "media_type": "application/json",
            "schema": "dmw-question-coverage/1",
            "derived_from": [],
            "content": record,
        },
    }


@dataclass(frozen=True, slots=True)
class _Consolidated:
    edits: list[JsonValue]
    by_item: dict[str, dict[str, JsonValue]]
    """The report's results by the last two digits of the item, or of a suggestion's number."""
    matches: list[JsonValue]


def _consolidated(
    tmp_path: Path,
    *,
    record: JsonValue = None,
    coverage: str = "none",
    staged: tuple[JsonValue, ...] = (),
) -> _Consolidated:
    """The model asks PERSONS (`…31`), of a monastery (`…32`) and of a date (`…33`). The change
    set changes `…32`, drops `…33`, asks PERSONS again as `…41`, asks it in other words as `…42`
    and asks a new question `…43` that has no expected answer yet; with `record`, it holds
    propose's coverage artifact too, and `staged` holds what an earlier run staged in it."""
    existing = [
        _unit(ASKED, PERSONS),
        _unit(f"{QUESTION_ITEM}32@{'2' * 40}", "Where does a person live?"),
        _unit(f"{QUESTION_ITEM}33@{'7' * 40}", "When was the petition dated?"),
    ]
    items: list[JsonValue] = [
        _changed("32", "modified", "3", "In which monastery does a person live?"),
        _changed("33", "removed", None, "When was the petition dated?"),
        _changed("41", "added", "4", PERSONS),
        _changed("42", "added", "5", "Which persons are named in the register?"),
        _changed("43", "added", "6", "Which benefice did a cleric ask for?"),
    ]
    items.extend(staged)
    if record is not None:
        items.append(_coverage_artifact(record))
    candidates: JsonValue = {"change_set_id": CHANGE_SET, "head": HEAD, "items": items}
    written = _run(
        "consolidate-competency-questions.py",
        {
            "inputs": {"candidates": candidates, "existing": existing},
            "parameters": {"similarity": 0.7, "coverage": coverage},
        },
        tmp_path,
    )
    assert set(written) == {"consolidated", "report", "matches"}
    consolidated, report, matches = written["consolidated"], written["report"], written["matches"]
    assert output_value_problems(ValueKind.CHANGE_SET, consolidated) == ()
    assert value_problems(ValueKind.CHECK_REPORT, report) == ()
    assert value_problems(ValueKind.ITEM_REFS, matches) == ()
    assert isinstance(consolidated, dict)
    assert isinstance(matches, list)
    assert (consolidated["change_set_id"], consolidated["head"]) == (CHANGE_SET, HEAD)
    edits = consolidated["edits"]
    assert isinstance(edits, list)
    by_item: dict[str, dict[str, JsonValue]] = {}
    for result in each(report, "results"):
        assert isinstance(result, dict)
        by_item[str(result["check_id"]).split("@")[0][-2:]] = result
    return _Consolidated(edits, by_item, matches)


def _focus(result: dict[str, JsonValue]) -> list[object]:
    return [at(found, "focus") for found in each(result, "findings")]


def test_consolidation_removes_a_repeat_flags_a_duplicate_and_keeps_the_rest_new(
    tmp_path: Path,
) -> None:
    """Spec: workflow-design-proposal.md 0.4, `consolidate`: "Gives a candidate that matches an
    existing question that question's ID; flags possible duplicates and never merges them;
    makes the rest new questions, 'not checked'" (D5, Johannes 3 Nov 09:15). It stages the
    repeat's removal on the change set it was given, so the data model's question stands with
    its ID; a possible duplicate gets a finding and no edit; a changed question keeps its ID; a
    dropped one is shown to decide (0.8 R15). Without a coverage record nothing else is read."""
    made = _consolidated(tmp_path)

    assert made.edits == [REMOVE_REPEAT], "only the repeat goes; nothing is merged"
    assert sorted(made.by_item) == ["32", "33", "41", "42", "43"], "only the changed questions"
    assert at(made.by_item["32"], "consolidation") == "update"
    dropped = made.by_item["33"]
    assert (at(dropped, "consolidation"), at(dropped, "status")) == ("dropped", "fail")
    repeated = made.by_item["41"]
    assert at(repeated, "consolidation") == "same_question"
    assert _focus(repeated)[0] == ASKED, "it names the question that keeps its ID"
    worded = made.by_item["42"]
    assert (at(worded, "consolidation"), at(worded, "status")) == ("possible_duplicate", "fail")
    assert ASKED in _focus(worded)
    new = made.by_item["43"]
    assert (at(new, "consolidation"), at(new, "status"), at(new, "check_status")) == (
        "new",
        "pass",
        "not_checked",
    )
    assert (at(made.matches[0], "ref"), at(made.matches[0], "score")) == (ASKED, 1.0)


def _row(question: str | None, text: str) -> dict[str, JsonValue]:
    """One row of propose's question coverage record (`dmw-question-coverage/1`). It claims no
    check result: the check step after the coverage step gives that."""
    return {
        "question": question,
        "text": text,
        "origin": "reviewed" if question else "suggested_by_agent",
        "answer": "open",
        "by": [],
        "argument": "The entries name no benefice yet.",
        "evidence": [],
    }


OFFICE: Final = "Which office did a cleric hold?"
"""A question the modelling agent finds missing and suggests in its coverage record."""


def test_the_coverage_step_reads_the_coverage_artifact_and_stages_the_suggested_questions(
    tmp_path: Path,
) -> None:
    """Spec: 0.4, Modelling steps 8 and 9, §0 (a "Coverage artifact"), D4 and L-A: propose adds
    its coverage record to the change set as a `dmw-question-coverage/1` artifact, and step 9 is
    the consolidate step again, now requiring the record. A changed question it does not name
    fails, and so does a row for a question neither the change set nor the data model has. A
    suggested question is consolidated like the others: one that repeats a question the data
    model asks is not staged; the rest are staged as new questions, "not checked", tagged as
    the agent's."""
    rows: list[JsonValue] = [
        _row(f"{QUESTION_ITEM}43", "Which benefice did a cleric ask for?"),
        _row(f"{QUESTION_ITEM}42", "Which persons are named in the register?"),
        _row(f"{QUESTION_ITEM}99", "Which abbey is meant?"),
        _row(None, PERSONS),
        _row(None, OFFICE),
    ]
    record: JsonValue = {"entries": ["fictional-entry@1"], "questions": rows}

    made = _consolidated(tmp_path, record=record, coverage="required")

    suggested: JsonValue = {
        "operation": "create",
        "content": {
            "kind": "competency_question",
            "question": OFFICE,
            "sparql": None,
            "example_answer": None,
            "expected_result": None,
            "tags": ["suggested-by-agent"],
        },
    }
    assert made.edits == [REMOVE_REPEAT, suggested]
    assert at(made.by_item["43"], "status") == "pass", "named, so covered"
    assert "not_covered" in [at(found, "rule") for found in each(made.by_item["32"], "findings")]
    repeated, office = made.by_item["-1"], made.by_item["-2"]
    assert (at(repeated, "origin"), at(repeated, "consolidation")) == (
        "suggested_by_agent",
        "same_question",
    )
    assert _focus(repeated)[0] == ASKED, "first the question the data model asks already"
    assert (at(office, "consolidation"), at(office, "check_status")) == ("new", "not_checked")
    rules = {
        str(at(found, "rule")): at(found, "focus") for found in each(made.by_item["ge"], "findings")
    }
    assert rules == {"unknown_question": f"{QUESTION_ITEM}99"}


def test_a_rerun_of_the_coverage_step_stages_a_suggested_question_once(tmp_path: Path) -> None:
    """Spec: 0.4, Modelling step 11, "Talk with the agent, which loops back to 9": the coverage
    step runs again on the change set where its first run staged the agent's suggestion. The
    record still names the suggestion by its words (Sol r1 S1); the staged question is that
    suggestion, so it is covered and not staged twice."""
    office = _changed("51", "added", "9", OFFICE)
    content = office["content"]
    assert isinstance(content, dict)
    content["tags"] = ["suggested-by-agent"]
    rows: list[JsonValue] = [
        _row(f"{QUESTION_ITEM}{item}", "A reviewed question.") for item in ("32", "42", "43")
    ]
    rows.append(_row(None, OFFICE))
    record: JsonValue = {"entries": ["fictional-entry@1"], "questions": rows}

    made = _consolidated(tmp_path, record=record, coverage="required", staged=(office,))

    assert made.edits == [REMOVE_REPEAT], "the suggestion is staged already"
    assert [at(found, "rule") for found in each(made.by_item["51"], "findings")] == []
    assert at(made.by_item["-1"], "consolidation") == "staged_already"


def test_the_coverage_step_fails_closed_without_the_coverage_artifact(tmp_path: Path) -> None:
    """Spec: D4: where the record is required, a change set without its coverage artifact is a
    finding, never a pass; consolidating the questions still stages the repeat's removal."""
    made = _consolidated(tmp_path, coverage="required")

    assert made.edits == [REMOVE_REPEAT]
    assert at(made.by_item["ge"], "status") == "fail"
    assert [at(found, "rule") for found in each(made.by_item["ge"], "findings")] == ["no_record"]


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
