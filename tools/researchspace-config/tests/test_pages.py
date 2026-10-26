"""Readable generated pages: one label per resource in the UI language, release-scoped."""

import html
import json
import re
from pathlib import Path
from urllib.parse import quote

import pytest
from rdflib import Dataset, URIRef
from rdflib.query import ResultRow

from dmw_researchspace.generate import BASE, generate, identifier

EX = "https://fictional.example/"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
RELEASE = """@prefix ex: <https://fictional.example/> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix prov: <http://www.w3.org/ns/prov#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
ex:v1 { ex:v1 dct:hasPart ex:model, ex:data, ex:data-prov . }
ex:model { ex:Regest a <http://www.w3.org/2002/07/owl#Class> ;
  rdfs:label "Regest"@en, "Regest"@de ;
  rdfs:comment "A summary"@en-GB, "Eine Zusammenfassung"@de, "RG-1" .
 ex:Place a <http://www.w3.org/2002/07/owl#Class> .
 ex:date rdfs:label "stated date"@en, "angegebenes Datum"@de .
 ex:place rdfs:label "place"@en, "Ort"@de .
 ex:note rdfs:label "Notiz"@de, "note" . }
ex:shapes { ex:Shape a sh:NodeShape ; sh:targetClass ex:Regest ;
 sh:property [ sh:path ex:place ; sh:class ex:Place ; sh:maxCount 1 ] . }
ex:data { ex:regest a ex:Regest ; ex:date "1451-02-27" ; ex:note "fictional" ;
  ex:place ex:mainz, ex:bingen .
 ex:mainz a ex:Place ; rdfs:label "Mainz"@de, "Mayence"@fr .
 ex:bingen a ex:Place .
 ex:curator a prov:Person . }
ex:outside { ex:date rdfs:label "Wrong property label"@en .
 ex:bingen rdfs:label "Wrong place label"@en .
 ex:curator rdfs:label "Wrong personal name" .
 ex:unreleased rdfs:label "Unreleased"@en . }
ex:data-prov { ex:data prov:has_provenance ex:data-prov ;
 prov:generatedAtTime "2026-10-25T21:53:42Z"^^xsd:dateTime ;
 dct:source ex:thread-result ; prov:wasGeneratedBy ex:activity .
 ex:activity prov:wasAssociatedWith ex:curator . }
"""


@pytest.fixture
def release(tmp_path: Path) -> tuple[Path, Dataset]:
    path = tmp_path / "release.trig"
    path.write_text(RELEASE, encoding="utf-8")
    data = Dataset(default_union=True)
    data.parse(path, format="trig")
    return path, data


def build(source: Path, output: Path, languages: str = "") -> str:
    config = output.parent / "labels.toml"
    config.write_text(f'label_predicates = ["{RDFS}label"]\n{languages}', encoding="utf-8")
    generate(source, config, output, [EX + "model"], EX + "v1", [EX + "shapes"])
    return (
        output / "data/templates" / (quote("Template:" + EX + "Regest", safe="") + ".html")
    ).read_text(encoding="utf-8")


def query(page: str, marker: str) -> str:
    found = [html.unescape(q) for q in re.findall("query='([^']*)'", page) if marker in q]
    assert len(found) == 1
    return found[0]


def rows(data: Dataset, sparql: str, subject: str = EX + "regest") -> list[ResultRow]:
    result = list(data.query(sparql.replace("??", f"<{subject}>")))
    assert all(isinstance(row, ResultRow) for row in result)
    return result  # type: ignore[return-value]


def table_for(data: Dataset, page: str, subject: str) -> list[tuple[str, str, str, bool]]:
    return [
        (str(row.propertyLabel), str(row.valueLabel), str(row.value), bool(row.first))
        for row in rows(data, query(page, "?first"), subject)
    ]


def table(data: Dataset, page: str) -> list[tuple[str, str, str, bool]]:
    return table_for(data, page, EX + "regest")


def test_each_predicate_and_value_appears_once_in_the_ui_language(
    release: tuple[Path, Dataset], tmp_path: Path
) -> None:
    # Spec: rs-page-polish brief: one row per predicate, labelled in the UI language with a
    # fallback; linked entities by label; values only from the release's graphs (Q-137 (a)).
    source, data = release
    page = build(source, tmp_path / "out")
    assert table(data, page) == [
        ("note", "fictional", "fictional", True),  # untagged when no English label
        ("place", "bingen", EX + "bingen", True),  # unlabelled in the release: local name
        ("place", "Mainz", EX + "mainz", False),  # any language when none is preferred
        ("stated date", "1451-02-27", "1451-02-27", True),
        ("type", "Regest", EX + "Regest", True),
    ]
    assert "Wrong" not in str(table(data, page))


def test_configured_ui_language_selects_labels_and_ui_prop(
    release: tuple[Path, Dataset], tmp_path: Path
) -> None:
    # Spec: rs-page-polish brief: "labelled in the UI language with a sensible fallback".
    source, data = release
    output = tmp_path / "out"
    page = build(source, output, 'ui_languages = ["de", "en"]')
    labels = {(label, value) for label, value, _, _ in table(data, page)}
    assert ("angegebenes Datum", "1451-02-27") in labels
    assert ("Ort", "Mainz") in labels and ("Notiz", "fictional") in labels
    assert "preferredLanguages = de,en\n" in (output / "config/ui.prop").read_text()


def test_title_is_one_label_with_local_name_fallback(
    release: tuple[Path, Dataset], tmp_path: Path
) -> None:
    # Spec: orchestrator review: the <h1> must show one label, not all labels joined.
    source, data = release
    title = query(build(source, tmp_path / "out"), "SELECT ?label WHERE")
    assert [str(row.label) for row in rows(data, title, EX + "Regest")] == ["Regest"]
    assert [str(row.label) for row in rows(data, title, EX + "regest")] == ["regest"]
    assert [str(row.label) for row in rows(data, title, EX + "unreleased")] == ["unreleased"]


def test_provenance_names_only_what_the_release_carries(
    release: tuple[Path, Dataset], tmp_path: Path
) -> None:
    # Spec: rs-page-polish brief: who (a display name if released, otherwise "a DMW user"),
    # which result ("Thread result" link) and a readable date; no unreleased personal data.
    source, data = release
    page = build(source, tmp_path / "out")
    found = rows(data, query(page, "?whoName"))
    assert [(str(r.whoName), str(r.who), str(r.result)) for r in found] == [
        ("a DMW user", EX + "curator", EX + "thread-result")
    ]
    template = html.unescape(page)
    assert "Thread result</a>" in template and '{{dateTimeFormat when.value "LLL"}}' in template
    data.graph(URIRef(EX + "data")).parse(
        data=f'<{EX}curator> <{RDFS}label> "Cora Curator (fictional)" .', format="turtle"
    )
    found = rows(data, query(page, "?whoName"))
    assert [str(r.whoName) for r in found] == ["Cora Curator (fictional)"]


def test_open_in_dmw_is_a_link_without_the_raw_iri(
    release: tuple[Path, Dataset], tmp_path: Path
) -> None:
    # Spec: rs-page-polish brief: "Open in DMW" as a proper link; IRIs only as secondary detail.
    source, _ = release
    page = build(source, tmp_path / "out")
    assert '<a class="btn btn-default" href="[[this]]" rel="noopener noreferrer">' in page
    assert "Open in DMW</a>" in page and "Open in DMW:" not in page
    assert "Open form" in page


def test_form_loads_a_link_with_several_labels_once(
    release: tuple[Path, Dataset], tmp_path: Path
) -> None:
    # Spec: orchestrator review: a link value with two labels loaded twice, breaking
    # maxOccurs 1 and the save diff.
    source, data = release
    build(source, tmp_path / "out")
    form = (
        tmp_path
        / "out/data/templates"
        / (quote(BASE + "forms/" + identifier(EX + "Regest"), safe="") + ".html")
    ).read_text(encoding="utf-8")
    (field,) = json.loads(html.unescape(re.findall("fields='([^']*)'", form)[0]))
    assert field["maxOccurs"] == 1
    current = field["selectPattern"].replace("$subject", f"<{EX}regest>")
    assert sorted((str(r.value), str(r.label)) for r in rows(data, current)) == [
        (EX + "bingen", EX + "bingen"),
        (EX + "mainz", "Mainz"),
    ]
    suggest = field["autosuggestionPattern"].replace("$token", '"main"')
    assert [(str(r.value), str(r.label)) for r in rows(data, suggest)] == [(EX + "mainz", "Mainz")]


@pytest.mark.parametrize(
    "languages, comments",
    [("", ["A summary", "RG-1"]), ('ui_languages = ["de"]', ["Eine Zusammenfassung", "RG-1"])],
)
def test_tagged_values_show_once_in_the_best_language(
    release: tuple[Path, Dataset], tmp_path: Path, languages: str, comments: list[str]
) -> None:
    # Spec: rs-page-polish brief: no duplicates. A class labelled "Regest"@en and
    # "Regest"@de showed its label twice; untagged values always show.
    source, data = release
    output = tmp_path / "out"
    build(source, output, languages)
    model_page = (output / "data/templates" / (quote(EX + "Regest", safe="") + ".html")).read_text(
        encoding="utf-8"
    )
    shown = [
        (label, value, first)
        for label, value, _, first in table_for(data, model_page, EX + "Regest")
        if label in {"label", "comment"}
    ]
    assert shown == [
        ("comment", comments[0], True),
        ("comment", comments[1], False),
        ("label", "Regest", True),
    ]


@pytest.mark.parametrize(
    "extra, message",
    [
        ('ui_languages = ["EN_us"]', "BCP 47"),
        ("ui_languages = []", "BCP 47"),
        ('ui_languages = "en"', "list of language tags"),
        ("types = []", "only label_predicates and ui_languages"),
    ],
)
def test_ui_language_configuration_is_validated(
    release: tuple[Path, Dataset], tmp_path: Path, extra: str, message: str
) -> None:
    source, _ = release
    with pytest.raises(ValueError, match=message):
        build(source, tmp_path / "out", extra)
