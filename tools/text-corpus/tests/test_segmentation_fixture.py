"""The fixture the server's "Improve the segmentation" end-to-end test plays the connector
with (server/tests/e2e/fixtures/segmentation-improvement.json) is what this converter makes:
a fictional order in § articles is one flat document by the default rules, which looks
poor, and is cut into its articles by the rules the agent proposes."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from dmw_text_corpus.conversion import convert
from dmw_text_corpus.rules import default_rules_value, rules_from_value
from tests.library_tools import REPOSITORY, library_tool

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

FIXTURE = REPOSITORY / "server/tests/e2e/fixtures/segmentation-improvement.json"


def _converted(fixture: dict[str, object], rules: object, root: Path) -> list[object]:
    folder = root / "upload"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / str(fixture["file"])).write_text(str(fixture["text"]), encoding="utf-8")
    target = root / "documents.jsonl"
    convert(folder, rules_from_value(rules), target)
    return [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]


def test_the_default_rules_make_one_flat_document_that_looks_poor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    tool = library_tool("convert-text-documents", monkeypatch, tmp_path)
    folder = tmp_path / "upload"
    folder.mkdir()
    (folder / fixture["file"]).write_text(fixture["text"], encoding="utf-8")
    rules = rules_from_value(default_rules_value())

    findings = convert(folder, rules, tmp_path / "documents.jsonl")

    assert tool.looks_poor(findings)
    assert _converted(fixture, default_rules_value(), tmp_path / "again") == fixture["flat"]


def test_the_proposed_rules_cut_the_articles(tmp_path: Path) -> None:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    (tmp_path / "proposed").mkdir()

    records = _converted(fixture, fixture["proposed_rules"], tmp_path / "proposed")

    assert records == fixture["improved"]
    tree = fixture["improved"][0]["segments"]
    assert [child["type"] for child in tree["children"]] == [
        "preamble",
        "article",
        "article",
        "article",
    ]
