"""Spec: M4 P7 (3 Dec): the shared regest view's repository runs `dmw-regest-view` on a Turtle file
and gets the served body (`dmw-regest-view/2`) D's projection makes, with no server; its
blank nodes come out as individuals, as on DMW's pages."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.regest_view_export import main

if TYPE_CHECKING:
    from pathlib import Path

PREFIXES: Final = """
@prefix e: <https://example.invalid/> .
@prefix oa: <http://www.w3.org/ns/oa#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix schema: <https://schema.org/> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix dmwt: <https://w3id.org/hisqu/dmw/terms#> .
"""
MODULE: Final = (
    PREFIXES
    + """
e:Person a owl:Class ; rdfs:label "Person"@en .
e:amount a owl:ObjectProperty ; rdfs:label "amount"@en .
"""
)
DATA: Final = (
    PREFIXES
    + """
e:doc schema:text "Ada paid twelve" ; dmwt:start 0 ; dmwt:end 15 .
e:s oa:hasTarget e:target .
e:target oa:hasSource e:doc ; oa:hasSelector e:q, e:pos .
e:q a oa:TextQuoteSelector ; oa:exact "twelve" .
e:pos a oa:TextPositionSelector ; oa:start 9 ; oa:end 15 .
e:m1 rdf:subject e:ada ; rdf:predicate rdf:type ; rdf:object e:Person ; dct:isPartOf e:s .
e:m2 rdf:subject e:ada ; rdf:predicate e:amount ; rdf:object _:sum ; dct:isPartOf e:s .
e:m3 rdf:subject _:sum ; rdf:predicate rdf:value ; rdf:object "12" ; dct:isPartOf e:s .
"""
)


def _files(folder: Path) -> list[str]:
    (folder / "data.ttl").write_text(DATA, encoding="utf-8")
    (folder / "module.ttl").write_text(MODULE, encoding="utf-8")
    return [str(folder / "data.ttl"), "--ontology", str(folder / "module.ttl"), "--language", "en"]


def test_a_turtle_file_reads_as_the_served_body_with_its_blank_nodes(tmp_path: Path) -> None:
    out = tmp_path / "out" / "view.json"
    assert main([*_files(tmp_path), "-o", str(out)]) == 0
    body = json.loads(out.read_text(encoding="utf-8"))
    assert body["format"] == "dmw-regest-view/2"
    assert [part["text"] for part in body["parts"]] == ["Ada paid twelve"]
    ((statement,),) = [result["statements"] for result in body["results"]]
    assert [(e["start"], e["end"], e["quote"]) for e in statement["evidence"]] == [
        (9, 15, "twelve")
    ]
    blanks = [
        individual["key"]
        for individual in body["individuals"]
        if individual["key"].startswith("_:")
    ]
    assert len(blanks) == 1
    amount = next(
        row for row in statement["rows"] if row["predicate"] == "https://example.invalid/amount"
    )
    assert amount["value"] == {"individual": blanks[0]}


def test_the_same_files_give_the_same_body(tmp_path: Path) -> None:
    # A rerun on unchanged files must not move the document's or the data model's IDs, so a
    # saved body and a new one compare.
    first, second = tmp_path / "first.json", tmp_path / "second.json"
    arguments = _files(tmp_path)
    assert main([*arguments, "-o", str(first)]) == 0
    assert main([*arguments, "-o", str(second)]) == 0
    assert first.read_bytes() == second.read_bytes()


def test_a_file_that_is_no_view_profile_is_refused(tmp_path: Path) -> None:
    profile = tmp_path / "profile.json"
    profile.write_text('{"schema": "something-else/1", "content": {}}', encoding="utf-8")
    with pytest.raises(ValueError, match="no view profile"):
        main([*_files(tmp_path), "--profile", str(profile), "-o", str(tmp_path / "view.json")])
