"""M3-9-C10: lexical editing must preserve RDF literal identity on replacement."""

import html
import json
import re
from pathlib import Path
from urllib.parse import quote

import pytest
from rdflib import DCTERMS, Dataset, Literal, URIRef
from rdflib.query import ResultRow

from dmw_researchspace.generate import BASE, generate, identifier

EX = "urn:fictional:"
EDTF = "http://id.loc.gov/datatypes/edtf/EDTF"
XSD = "http://www.w3.org/2001/XMLSchema#"


def generated(tmp_path: Path, datatype: str, extra: str = "") -> tuple[str, dict[str, object]]:
    release = tmp_path / "release.trig"
    release.write_text(
        f"""@prefix sh: <http://www.w3.org/ns/shacl#> .
<{EX}publication> {{ <{EX}publication> <http://purl.org/dc/terms/hasPart>
 <{EX}model>, <{EX}shapes>, <{EX}data> . }}
<{EX}model> {{ <{EX}Factoid> a <http://www.w3.org/2002/07/owl#Class> . }}
<{EX}shapes> {{ <{EX}Shape> a sh:NodeShape ; sh:targetClass <{EX}Factoid> ;
 sh:property [ sh:path <{EX}date> ; sh:datatype <{datatype}> ;
 sh:minCount 1 ; sh:maxCount 1 {extra} ] . }}""",
        encoding="utf-8",
    )
    config = tmp_path / "labels.toml"
    config.write_text('label_predicates = ["http://www.w3.org/2000/01/rdf-schema#label"]')
    output = tmp_path / "out"
    generate(release, config, output, [EX + "model"], EX + "publication", [EX + "shapes"])
    page = (
        output
        / "data/templates"
        / (quote(BASE + "forms/" + identifier(EX + "Factoid"), safe="") + ".html")
    ).read_text()
    coverage = json.loads((output / "coverage.json").read_text())["classes"][0]
    return page, coverage


def test_custom_literal_replacement_keeps_datatype(tmp_path: Path) -> None:
    # Spec: M3-9-C10 requires EDTF to load and replace without an unknown-XSD error.
    page, coverage = generated(tmp_path, EDTF)
    match = re.search("fields='([^']*)'", page)
    assert match is not None
    field = json.loads(html.unescape(match[1]))[0]
    assert field["xsdDatatype"] == XSD + "string"
    subject, predicate = URIRef(EX + "factoid"), URIRef(EX + "date")
    old = Literal("1450/1451", datatype=URIRef(EDTF))
    new = Literal('1452? "fictional"', datatype=URIRef(EDTF))
    data = Dataset(default_union=True)
    publication = URIRef(EX + "publication")
    data.graph(publication).add((publication, DCTERMS.hasPart, URIRef(EX + "data")))
    graph = data.graph(URIRef(EX + "data"))
    graph.add((subject, predicate, old))
    rows = list(data.query(field["selectPattern"].replace("$subject", subject.n3())))
    assert len(rows) == 1 and isinstance(rows[0], ResultRow)
    assert rows[0][0] == Literal(str(old))
    for pattern, value in (("deletePattern", old), ("insertPattern", new)):
        graph.update(
            field[pattern]
            .replace("$subject", subject.n3())
            .replace("$value", Literal(str(value)).n3())
        )
    assert set(graph) == {(subject, predicate, new)}
    assert coverage["editable_paths"][0]["datatype"] == EDTF  # type: ignore[index]


@pytest.mark.parametrize(
    "datatype",
    [str(URIRef("http://www.w3.org/1999/02/22-rdf-syntax-ns#langString")), XSD + "anyURI"],
)
def test_literals_requiring_other_rdf_term_kinds_are_read_only(
    tmp_path: Path, datatype: str
) -> None:
    # Spec: M3-9-C10 requires a reason when a datatype cannot be edited safely.
    page, coverage = generated(tmp_path, datatype)
    assert coverage["editable_paths"] == []
    assert datatype in page
    assert "read-only" in page


def test_custom_typed_choices_are_read_only_with_reason(tmp_path: Path) -> None:
    # Spec: M3-9-C10 refuses editing when the control cannot preserve typed choices.
    page, coverage = generated(tmp_path, EDTF, f'; sh:in ("1450"^^<{EDTF}>)')
    assert coverage["editable_paths"] == []
    assert "custom datatype choices require typed selection" in page
