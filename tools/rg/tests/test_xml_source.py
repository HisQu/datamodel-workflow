"""Fictional XML checks the 2026 split, markup and error behavior."""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING

import pytest

from dmw_rg.conversion import convert_corpus
from dmw_rg.prepare import converted
from dmw_rg.source import SourceError

if TYPE_CHECKING:
    from pathlib import Path

XML = """<rg vol="10">
<petentenvita id="11000001"><head id="11000001-0"><nam>Ada</nam> (Fabel).</head>
<regest id="11000001-1">First <ort>Example</ort>,
[uncertain] <seite n="3"/>reference.</regest>
<regest id="11000001-2">Second.</regest>
<personenindex><person><name>Must stay outside the text</name></person></personenindex>
</petentenvita>
<petentenvita id="11000002"><head id="11000002-0">Bo.</head>
<regest id="11000002-1">An upstream corrected single regest.</regest></petentenvita>
</rg>"""


def test_xml_uses_upstream_splits_and_excludes_indexes(tmp_path: Path) -> None:
    source = tmp_path / "rg_xml"
    source.mkdir()
    file = source / "rg10.xml"
    file.write_text(XML, encoding="utf-8")
    output = tmp_path / "output"
    manifest = convert_corpus(source.parent, output)
    documents = [
        json.loads(line) for line in (output / "documents/rg10.jsonl").read_bytes().splitlines()
    ]
    assert documents[0]["text"] == "Ada (Fabel).\nFirst Example, [uncertain] reference.\nSecond."
    assert documents[1]["text"] == "Bo.\nAn upstream corrected single regest."
    assert manifest["counts"] == {
        "documents": 2,
        "entity_annotations_not_carried": 0,
        "entries": 2,
        "entries_left_out": 0,
        "findings_by_code": {},
        "findings_by_severity": {},
        "segments": {"entry": 2, "head": 2, "subentry": 3, "total": 7},
        "source_subentries": 3,
        "text_characters": sum(len(document["text"]) for document in documents),
    }
    volume = json.loads((output / "manifest.json").read_bytes())["volumes"][0]
    assert volume["source"]["sha256"] == hashlib.sha256(file.read_bytes()).hexdigest()


def test_prepare_prefers_current_xml_over_stale_json(tmp_path: Path) -> None:
    (tmp_path / "rg_xml").mkdir()
    (tmp_path / "rg_json").mkdir()
    (tmp_path / "rg_xml/rg10.xml").write_text(XML, encoding="utf-8")
    (tmp_path / "rg_json/rg10.json").write_text("{}", encoding="utf-8")
    output = converted(tmp_path, tmp_path / "work")
    assert len((output / "documents/rg10.jsonl").read_bytes().splitlines()) == 2


def test_prepare_keeps_old_clones_readable(tmp_path: Path) -> None:
    (tmp_path / "rg_xml").mkdir()
    (tmp_path / "rg_json").mkdir()
    (tmp_path / "rg_xml/rg1.xml").write_text("<rg><lemma/></rg>", encoding="utf-8")
    (tmp_path / "rg_json/rg1.json").write_text(
        '{"10100001":{"header":{"text":"Fictional."}}}', encoding="utf-8"
    )
    output = converted(tmp_path, tmp_path / "work")
    assert b"Fictional." in (output / "documents/rg1.jsonl").read_bytes()


@pytest.mark.parametrize("xml", ["<rg><petentenvita>", "<old/>", "<rg><lemma/></rg>"])
def test_malformed_or_obsolete_xml_is_refused(tmp_path: Path, xml: str) -> None:
    (tmp_path / "rg1.xml").write_text(xml, encoding="utf-8")
    with pytest.raises(SourceError):
        convert_corpus(tmp_path, tmp_path / "output")
