"""Q-137 (a): generated reads use only the configured release's named members."""

import html
import json
import re
from pathlib import Path
from urllib.parse import quote

import pytest
from rdflib import DCTERMS, Dataset, URIRef
from rdflib.query import ResultRow

from dmw_researchspace.generate import BASE, CONFIG, generate, identifier

EX = "https://fictional.example/"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"


@pytest.fixture
def release(tmp_path: Path) -> tuple[Path, Path, Dataset]:
    path = tmp_path / "release.trig"
    path.write_text(
        """@prefix ex: <https://fictional.example/> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix prov: <http://www.w3.org/ns/prov#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
ex:v1 { ex:v1 dct:hasPart ex:model, ex:labels, ex:shapes, ex:old, ex:old-prov . }
ex:v2 { ex:v2 dct:hasPart ex:model, ex:labels, ex:shapes, ex:current, ex:current-prov . }
ex:model { ex:Person a <http://www.w3.org/2002/07/owl#Class> ; rdfs:label "Person" .
 ex:surface rdfs:subPropertyOf rdfs:label . }
ex:labels { ex:date rdfs:label "Date" . ex:Witness rdfs:label "Witness" . }
ex:outside { ex:Person rdfs:label "Wrong class label" .
 ex:date rdfs:label "Wrong property label" . ex:person ex:surface "Wrong person label" .
 ex:Witness rdfs:label "Wrong choice label" . }
ex:shapes { ex:Shape a sh:NodeShape ; sh:targetClass ex:Person ;
 sh:property [ sh:path ex:date ; sh:datatype xsd:string ],
 [ sh:path ex:customDate ; sh:datatype <http://id.loc.gov/datatypes/edtf/EDTF> ],
 [ sh:path ex:friend ; sh:class ex:Person ],
 [ sh:path ex:role ; sh:in (ex:Witness ex:Unlabelled) ] . }
ex:old { ex:person a ex:Person ; ex:surface "Old name" ; ex:date "1431-03-07" ;
 ex:customDate "1431?"^^<http://id.loc.gov/datatypes/edtf/EDTF> ; ex:friend ex:person .
 ex:old-only a ex:Person ; rdfs:label "Old only" . }
ex:current { ex:person a ex:Person ; ex:surface "Current name" ; ex:date "1431-03-08" ;
 ex:customDate "1432?"^^<http://id.loc.gov/datatypes/edtf/EDTF> ; ex:friend ex:person . }
ex:old-prov { ex:old prov:has_provenance ex:old-prov ;
 prov:generatedAtTime "2026-10-24T12:00:00Z"^^xsd:dateTime ;
 dct:source ex:thread-result-1 ; prov:wasGeneratedBy ex:activity-1 .
 ex:activity-1 prov:wasAssociatedWith ex:alice . }
ex:current-prov { ex:current prov:has_provenance ex:current-prov ;
 prov:generatedAtTime "2026-10-25T12:00:00Z"^^xsd:dateTime ;
 dct:source ex:thread-result-2 ; prov:wasGeneratedBy ex:activity-2 .
 ex:activity-2 prov:wasAssociatedWith ex:bob . }
""",
        encoding="utf-8",
    )
    config = tmp_path / "config.toml"
    config.write_text(f'label_predicates = ["{RDFS}label"]', encoding="utf-8")
    data = Dataset(default_union=True)
    data.parse(path, format="trig")
    return path, config, data


def page(output: Path, resource: str) -> str:
    return (output / "data/templates" / (quote(resource, safe="") + ".html")).read_text()


def queries(content: str) -> list[str]:
    return [html.unescape(q) for q in re.findall("query='([^']*)'", content)]


def rows(data: Dataset, query: str) -> list[ResultRow]:
    result = list(data.query(query.replace("??", f"<{EX}person>")))
    assert all(isinstance(row, ResultRow) for row in result)
    return result  # type: ignore[return-value]


@pytest.mark.parametrize(
    "version, date, name", [(1, "1431-03-07", "Old name"), (2, "1431-03-08", "Current name")]
)
def test_generated_reads_follow_release_membership(
    release: tuple[Path, Path, Dataset], tmp_path: Path, version: int, date: str, name: str
) -> None:
    # Spec: Q-137 (a) retains history, but each generated configuration reads its own release.
    source, config, data = release
    output = tmp_path / "out"
    publication = EX + f"v{version}"
    generate(source, config, output, [EX + "model"], publication, [EX + "shapes"])
    individual = page(output, "Template:" + EX + "Person")
    values = next(q for q in queries(individual) if "?property ?value ?graph" in q)
    assert [str(row.value) for row in rows(data, values) if str(row.property) == EX + "date"] == [
        date
    ]
    assert {
        str(row.propertyLabel) for row in rows(data, values) if str(row.property) == EX + "date"
    } == {"Date"}
    labels = next(q for q in queries(individual) if "SELECT" in q and "?label" in q)
    assert {str(row.label) for row in rows(data, labels)} == {name}
    assert "mp-label" not in individual  # Its global label service reads the union.
    assert "{{#each bindings}}{{label.value}}" in individual
    assert "{{propertyLabel.value}}" in individual and "{{valueLabel.value}}" in individual
    model_labels = next(q for q in queries(page(output, EX + "Person")) if "?label" in q)
    assert {str(row.label) for row in rows(data, model_labels.replace("??", f"<{EX}Person>"))} == {
        "Person"
    }
    configurations = Dataset(default_union=True)
    configurations.parse(output / "configurations.trig", format="trig")
    patterns = list(configurations.objects(None, CONFIG.resource_label_sparql_pattern))
    assert patterns
    for pattern in patterns:
        query = "SELECT ?label WHERE { " + str(pattern).replace("?item", f"<{EX}person>") + " }"
        assert {str(row.label) for row in rows(data, query)} == {name}
    form = page(output, BASE + "forms/" + identifier(EX + "Person"))
    fields = json.loads(html.unescape(re.findall("fields='([^']*)'", form)[0]))
    for field in fields:
        query = field["selectPattern"].replace("$subject", f"<{EX}person>")
        if "autosuggestionPattern" in field:
            current = rows(data, query)
            assert [(str(row.value), str(row.label)) for row in current] == [(EX + "person", name)]
            suggestions = field["autosuggestionPattern"].replace("$token", '""')
            expected = {EX + "person", EX + "old-only"} if version == 1 else {EX + "person"}
            assert {str(row.value) for row in rows(data, suggestions)} == expected
            assert {
                str(row.label) for row in rows(data, suggestions) if str(row.value) == EX + "person"
            } == {name}
        elif "valueSetPattern" in field:
            assert {
                (str(row.value), str(row.label)) for row in rows(data, field["valueSetPattern"])
            } == {(EX + "Witness", "Witness"), (EX + "Unlabelled", EX + "Unlabelled")}
        elif field["label"] == EX + "date":
            assert [str(row.value) for row in rows(data, query)] == [date]
        else:
            assert [str(row.value) for row in rows(data, query)] == [
                "1431?" if version == 1 else "1432?"
            ]
    persistence = json.loads(html.unescape(re.findall("persistence='([^']*)'", form)[0]))
    assert persistence == {"type": "sparql", "targetGraphIri": publication}
    finder_queries = queries(page(output, BASE + "Finder"))
    for query in finder_queries:
        # QLever owns the text index; exercise its generated RDF join independently.
        query = re.sub(r"\?text <[^>]+contains-word>.*?contains-entity> \?label \.", "", query)
        found = rows(data, query)
        assert EX + "person" in {str(row.subject) for row in found}
        assert (EX + "old-only" in {str(row.subject) for row in found}) == (version == 1)
        if "?label WHERE" in query:
            assert {str(row.label) for row in found if str(row.subject) == EX + "person"} == {name}
    assert len(data.graph(URIRef(EX + "old"))) > 0
    manifest = json.loads((output / "manifest.json").read_text())
    assert EX + "outside" not in manifest["release_graphs"]
    assert manifest["separately_supplied_shapes_graphs"] == []


def test_provenance_is_joined_only_from_listed_graphs(
    release: tuple[Path, Path, Dataset], tmp_path: Path
) -> None:
    # Spec: owner brief requires who, which Thread result, when, only from release provenance.
    source, config, data = release
    output = tmp_path / "out"
    generate(source, config, output, [EX + "model"], EX + "v2", [EX + "shapes"])
    individual = page(output, "Template:" + EX + "Person")
    query = next(q for q in queries(individual) if "?who" in q)
    found = rows(data, query)
    assert len(found) == 1
    assert str(found[0].who) == EX + "bob"
    assert str(found[0].result) == EX + "thread-result-2"
    assert str(found[0].when) == "2026-10-25T12:00:00+00:00"
    assert "Open in DMW" in individual
    assert "{{#each bindings}}<p>Provenance:" in html.unescape(individual)
    data.graph(URIRef(EX + "v2")).remove(
        (URIRef(EX + "v2"), DCTERMS.hasPart, URIRef(EX + "current-prov"))
    )
    data.serialize(source, format="trig")
    generate(source, config, output, [EX + "model"], EX + "v2", [EX + "shapes"])
    individual = page(output, "Template:" + EX + "Person")
    query = next(q for q in queries(individual) if "?who" in q)
    assert rows(data, query) == []
    report = json.loads((output / "manifest.json").read_text())
    assert report["missing_provenance_graphs"] == [EX + "current-prov"]


def test_missing_release_or_model_membership_is_refused(
    release: tuple[Path, Path, Dataset], tmp_path: Path
) -> None:
    # Spec: Q-137 (a) gives no permission to fall back to the union graph.
    source, config, data = release
    with pytest.raises(ValueError, match="release.*hasPart"):
        generate(source, config, tmp_path / "out", [EX + "model"], EX + "absent")
    data.graph(URIRef(EX + "v2")).remove((URIRef(EX + "v2"), DCTERMS.hasPart, URIRef(EX + "model")))
    data.serialize(source, format="trig")
    with pytest.raises(ValueError, match="model graph is not listed"):
        generate(source, config, tmp_path / "out", [EX + "model"], EX + "v2")


@pytest.mark.parametrize(
    "shapes_iri",
    [EX + "id/items/shapes/versions/1", "urn:dmw:test:FIXTURE:shapes"],
)
def test_separate_shapes_are_reported_without_widening_value_reads(
    release: tuple[Path, Path, Dataset], tmp_path: Path, shapes_iri: str
) -> None:
    # Spec: orchestrator review permits separate item-version/fixture shapes as configuration,
    # while Q-137 (a) still scopes every displayed value to the release's named members.
    source, config, data = release
    separate = data.graph(URIRef(shapes_iri))
    separate += data.graph(URIRef(EX + "shapes"))
    data.graph(URIRef(EX + "v2")).remove(
        (URIRef(EX + "v2"), DCTERMS.hasPart, URIRef(EX + "shapes"))
    )
    separate.parse(
        data=f'<{EX}person> <{EX}date> "Outside date" ; <{EX}surface> "Outside label" . '
        f'<{EX}fixture-only> a <{EX}Person> ; <{RDFS}label> "Outside person" .',
        format="turtle",
    )
    data.serialize(source, format="trig")
    output = tmp_path / "out"
    generate(source, config, output, [EX + "model"], EX + "v2", [shapes_iri])
    manifest = json.loads((output / "manifest.json").read_text())
    coverage = json.loads((output / "coverage.json").read_text())
    assert manifest["shapes_graphs"] == [shapes_iri]
    assert manifest["separately_supplied_shapes_graphs"] == [shapes_iri]
    assert coverage["separately_supplied_shapes_graphs"] == [shapes_iri]
    assert coverage["classes"][0]["shapes_graph"] == shapes_iri
    assert shapes_iri not in manifest["release_graphs"]
    individual = page(output, "Template:" + EX + "Person")
    values = next(q for q in queries(individual) if "?property ?value ?graph" in q)
    assert {str(row.value) for row in rows(data, values) if str(row.property) == EX + "date"} == {
        "1431-03-08"
    }
    labels = next(q for q in queries(individual) if "?label" in q)
    assert {str(row.label) for row in rows(data, labels)} == {"Current name"}
    fields = json.loads(
        html.unescape(
            re.findall(
                "fields='([^']*)'", page(output, BASE + "forms/" + identifier(EX + "Person"))
            )[0]
        )
    )
    date = next(field for field in fields if field["label"] == EX + "date")
    assert {
        str(row.value)
        for row in rows(data, date["selectPattern"].replace("$subject", f"<{EX}person>"))
    } == {"1431-03-08"}
    finder = next(q for q in queries(page(output, BASE + "Finder")) if "?__token__" not in q)
    assert EX + "fixture-only" not in {str(row.subject) for row in rows(data, finder)}
