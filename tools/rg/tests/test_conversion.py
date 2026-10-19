from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from dmw_rg.conversion import OutputDirectoryNotEmptyError, convert_corpus
from dmw_rg.conversion_output import ConversionOutputError, open_conversion
from dmw_rg.findings import FindingCode
from dmw_rg.json_stream import iterate_object_members
from dmw_rg.source import read_entry
from tests.conftest import FIXTURE_SOURCE_DIRECTORY

if TYPE_CHECKING:
    from pathlib import Path


def _records(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _all_files(directory: Path) -> dict[str, bytes]:
    return {
        path.relative_to(directory).as_posix(): path.read_bytes()
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    }


def test_the_same_source_gives_the_same_bytes(tmp_path: Path, converted_directory: Path) -> None:
    second = tmp_path / "second"
    convert_corpus(FIXTURE_SOURCE_DIRECTORY, second)
    assert _all_files(second) == _all_files(converted_directory)
    assert b"\r\n" not in b"".join(_all_files(second).values())


def test_documents_are_head_and_subentries_on_lines_with_texts_as_given(
    converted_directory: Path,
) -> None:
    documents = _records(converted_directory / "documents" / "rg1.jsonl")
    assert [document["key"] for document in documents] == [
        "10100001",
        "10100002",
        "10100004",
        "10100003",
    ]
    assert documents[1] == {
        "key": "10100002",
        "metadata": {"volume": "RG 1"},
        "text": "Achatius Nicolai  cler. Wratislav. dioc.\n"
        "de benef. ad coll. ep. S 58 52v.\nde can. S 60 12.",
    }
    # An empty subentry keeps its line; a missing head leaves the first line empty.
    assert (
        documents[2]["text"]
        == "Adam abb. mon. s. Lamperti\n\no. s. Ben. Salzeburg. dioc. A 253 17v."
    )
    assert documents[3]["text"] == "\nMargarete in Wilkilch S 76 96."


def test_expected_segments_are_spans_of_the_source_texts(converted_directory: Path) -> None:
    documents = _records(converted_directory / "documents" / "rg1.jsonl")
    expected = _records(converted_directory / "segments" / "rg1.jsonl")
    text = str(documents[2]["text"])
    segments = expected[2]["segments"]
    assert isinstance(segments, list)
    assert [(s["type"], s["ordinal"], s["source_number"]) for s in segments] == [
        ("head", None, None),
        ("subentry", 1, "2"),
    ]
    assert [text[s["start"] : s["end"]] for s in segments] == [
        "Adam abb. mon. s. Lamperti",
        "o. s. Ben. Salzeburg. dioc. A 253 17v.",
    ]
    assert expected[3]["segments"] == [
        {"end": 31, "ordinal": 1, "source_number": "1", "start": 1, "type": "subentry"}
    ]


def test_anomalies_are_reported_not_fixed(converted_directory: Path) -> None:
    findings = {
        (finding["key"], finding["code"])
        for finding in _records(converted_directory / "findings.jsonl")
    }
    assert findings == {
        ("10100004", FindingCode.EMPTY_SUBENTRY),
        ("10100004", FindingCode.SEGMENT_PATHS_DIFFER_FROM_SOURCE_NUMBERS),
        ("10100003", FindingCode.KEY_OUT_OF_ORDER),
        ("10100003", FindingCode.MISSING_HEAD),
        ("10208693_AM_336", FindingCode.NON_STANDARD_KEY),
        ("10208693_AM_336", FindingCode.KEY_OUT_OF_ORDER),
        ("10208693_AM_336", FindingCode.REPLACEMENT_CHARACTER),
        ("11000002", FindingCode.NO_SUBENTRIES),
    }


def test_the_manifest_counts_and_hashes_everything(converted_directory: Path) -> None:
    manifest = json.loads((converted_directory / "manifest.json").read_bytes())
    counts = manifest["counts"]
    assert counts["entries"] == counts["documents"] == 8
    assert counts["segments"] == {"entry": 8, "head": 7, "subentry": 8, "total": 23}
    assert counts["source_subentries"] == 9
    assert counts["entity_annotations_not_carried"] == 2
    assert [volume["name"] for volume in manifest["volumes"]] == ["RG 1", "RG 2", "RG 10"]
    assert open_conversion(converted_directory).document_count == 8


def test_an_edited_output_is_refused(converted_directory: Path) -> None:
    documents = converted_directory / "documents" / "rg1.jsonl"
    documents.write_bytes(documents.read_bytes().replace(b"Abardus", b"Abardvs"))
    with pytest.raises(ConversionOutputError, match="does not match its manifest hash"):
        open_conversion(converted_directory)


def test_a_used_output_directory_is_refused(converted_directory: Path) -> None:
    with pytest.raises(OutputDirectoryNotEmptyError):
        convert_corpus(FIXTURE_SOURCE_DIRECTORY, converted_directory)


def test_unknown_and_duplicate_fields_are_findings() -> None:
    text = '{"1": {"header": {"text": "H", "note": "n"}, "subentries": {"1": "a", "1": "b"}}}'
    [(rg_id, value)] = list(iterate_object_members(iter([text])))
    read = read_entry(rg_id, value)
    assert read.entry is not None
    assert [subentry.text for subentry in read.entry.subentries] == ["a"]
    assert {(finding.code, finding.detail["field"]) for finding in read.findings} == {
        (FindingCode.UNEXPECTED_FIELD, "note"),
        (FindingCode.DUPLICATE_FIELD, "1"),
    }
