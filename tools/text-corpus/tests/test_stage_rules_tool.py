"""The DMW library's "Stage the proposed rules" tool
(server/seed/library/items/tools/stage-segmentation-rules.py) takes the rules from an agent's
reply and hands them on as a new version of the rules item; a reply without a rules value
stops with what to do. The proposal this test stages is one this package reads."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, cast

import pytest

from dmw_text_corpus.rules import default_rules_value, rules_from_value
from tests.library_tools import library_tool

if TYPE_CHECKING:
    from pathlib import Path

PROPOSED = {
    **cast("dict[str, object]", default_rules_value()),
    "levels": [
        {"segment_type": "article", "split": "pattern", "pattern": r"^§ \d+"},
        {"segment_type": "paragraph", "split": "paragraphs"},
    ],
}
CURRENT = {
    "ref": "01a17ad1-2147-702e-a8c0-f15bf4b9616f@" + "a" * 40,
    "kind": "artifact",
    "content": {"name": "Segmentation rules", "content": default_rules_value()},
}


def _reply(rules: object) -> str:
    return (
        "Each article opens with a line starting with §, so it is now a level.\n\n"
        f"```json\n{json.dumps(rules)}\n```"
    )


def test_the_reply_s_rules_become_the_rules_item_s_new_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = library_tool("stage-segmentation-rules", monkeypatch, tmp_path)

    staged = tool.staged_item(CURRENT, tool.proposed_rules(_reply(PROPOSED)))

    assert staged["ref"] == CURRENT["ref"]
    assert staged["kind"] == "artifact"
    assert staged["content"]["name"] == "Segmentation rules"
    assert staged["content"]["content"] == PROPOSED
    rules_from_value(staged["content"]["content"])


def test_rules_answered_inside_the_whole_rules_item_are_taken_from_its_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A real agent copied the rules item it was shown, with its name and schema, and changed
    the rules inside (walk dmw-sandbox-improve-segmentation-44a736f3-cc49)."""
    tool = library_tool("stage-segmentation-rules", monkeypatch, tmp_path)
    item = {
        "content": PROPOSED,
        "kind": "artifact",
        "media_type": "application/json",
        "name": "Segmentation rules",
        "schema": "dmw-text-segmentation/1",
    }

    assert tool.proposed_rules(_reply(item)) == PROPOSED


@pytest.mark.parametrize(
    ("reply", "says"),
    [
        ("I would cut at each §.", "holds no rules as a JSON code block"),
        ("```json\n{not json\n```", "are not valid JSON"),
        (
            _reply({"format": "dmw-text-segmentation/1"}),
            "do not fit dmw-text-segmentation/1 (file_suffixes, documents, levels, sizes)",
        ),
    ],
)
def test_a_reply_without_valid_rules_stops_with_what_to_do(
    reply: str, says: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = library_tool("stage-segmentation-rules", monkeypatch, tmp_path)

    with pytest.raises(SystemExit) as stopped:
        tool.proposed_rules(reply)

    assert says in str(stopped.value)
    assert 'Run "Propose segmentation rules" again' in str(stopped.value)
