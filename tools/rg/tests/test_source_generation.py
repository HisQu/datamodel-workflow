"""RG_data owns XML conversion; v2 verifies and records its generated JSON."""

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


def test_prepare_reads_rgdata_json_and_retains_generation(tmp_path: Path) -> None:
    source = tmp_path / "rg_json"
    source.mkdir()
    xml = tmp_path / "rg_xml"
    xml.mkdir()
    (xml / "rg1.xml").write_bytes(b"<rg><petentenvita/></rg>")
    content = b'{"10100001":{"header":{"text":"Ada."},"subentries":{"1":{"text":"Notice."}}}}'
    (source / "rg1.json").write_bytes(content)
    generation = {
        "format": "rgdata-json/1",
        "source_commit": "upstream-source",
        "patched_branch_commit": "local-patch",
        "volumes": [
            {
                "file": "rg1.json",
                "json_sha256": hashlib.sha256(content).hexdigest(),
                "xml_sha256": hashlib.sha256((xml / "rg1.xml").read_bytes()).hexdigest(),
            }
        ],
    }
    (source / "manifest.json").write_text(json.dumps(generation))
    output = converted(tmp_path, tmp_path / "work")
    manifest = json.loads((output / "manifest.json").read_bytes())
    assert manifest["source_generation"] == generation
    assert b"Ada.\\nNotice." in (output / "documents/rg1.jsonl").read_bytes()
    # A cached conversion must not hide an upstream XML change or edited JSON.
    (xml / "rg1.xml").write_bytes(b"<rg/>")
    with pytest.raises(SourceError, match="Stale RG_data export"):
        converted(tmp_path, tmp_path / "work")
    (xml / "rg1.xml").write_bytes(b"<rg><petentenvita/></rg>")
    (source / "rg1.json").write_bytes(content + b" ")
    with pytest.raises(SourceError, match="Stale RG_data export"):
        converted(tmp_path, tmp_path / "work")


def test_xml_is_not_a_v2_input(tmp_path: Path) -> None:
    (tmp_path / "rg1.xml").write_text("<rg><petentenvita/></rg>")
    with pytest.raises(SourceError, match="No RG volume files"):
        convert_corpus(tmp_path, tmp_path / "out")
