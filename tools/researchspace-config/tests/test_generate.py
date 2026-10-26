import html
import json
import re
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from urllib.parse import quote

import pytest
from rdflib import RDF, SH, Dataset, URIRef
from rdflib.plugins.sparql.parser import parseQuery, parseUpdate
from rdflib.query import ResultRow

from dmw_researchspace.generate import BASE, CONFIG, generate, identifier

FIXTURES = Path(__file__).parent / "fixtures"
EX = "http://127.0.0.1:8000/id/fictional/"
MODEL, SHAPES, PUBLICATION = EX + "model", EX + "shapes", EX + "publication/v1"
PERSON = EX + "Person"
XSD = "http://www.w3.org/2001/XMLSchema#"


@pytest.fixture
def release(tmp_path: Path) -> Path:
    path = tmp_path / "release.trig"
    path.write_text(
        (FIXTURES / "model.trig").read_text() + (FIXTURES / "shapes.trig").read_text(),
        encoding="utf-8",
    )
    return path


def build(release: Path, output: Path, shapes: list[str] | None = None) -> None:
    generate(
        release,
        FIXTURES / "types.toml",
        output,
        [MODEL],
        PUBLICATION,
        [SHAPES] if shapes is None else shapes,
    )


def template(output: Path, resource: str) -> str:
    return (output / "data/templates" / (quote(resource, safe="") + ".html")).read_text(
        encoding="utf-8"
    )


def attribute(page: str, name: str) -> str:
    match = re.search(rf"\b{name}='([^']*)'", page)
    assert match is not None
    return html.unescape(match[1])


def test_model_terms_are_read_only_and_forms_come_only_from_shapes(
    release: Path,
    tmp_path: Path,
) -> None:
    output = tmp_path / "out"
    build(release, output)
    data = Dataset()
    data.parse(output / "configurations.trig", format="trig")
    forms = list(data.quads((None, CONFIG.resource_form, None, None)))
    assert {str(obj) for _, _, obj, _ in forms} == {
        BASE + "forms/" + identifier(EX + name) for name in ("Person", "Factoid", "Participation")
    }
    assert any(str(s) == BASE + "config/" + identifier(PERSON) for s, _, _, _ in forms)
    assert URIRef(PERSON) not in {s for s, _, _, _ in forms}
    for _, _, form, _ in forms:
        page = template(output, str(form))
        assert json.loads(attribute(page, "persistence")) == {
            "type": "sparql",
            "targetGraphIri": PUBLICATION,
        }
        assert "targetInsertGraphIri" not in page
        for field in json.loads(attribute(page, "fields")):
            parseQuery(field["selectPattern"])
            parseUpdate(field["insertPattern"])
            parseUpdate(field["deletePattern"])
            assert "$subject" in field["insertPattern"] and "$value" in field["deletePattern"]
            for key in ("valueSetPattern", "autosuggestionPattern"):
                if key in field:
                    parseQuery(field[key])
    manifest = json.loads((output / "manifest.json").read_text())
    assert manifest["classes"] == 4
    assert "editable_types" not in manifest
    assert len(list(data.quads((None, CONFIG.resource_ontology_class, None, None)))) == 4
    for filename in manifest["generated_templates"]:
        if filename.startswith(quote(EX, safe="")):
            page = (output / "data/templates" / filename).read_text()
            assert "semantic-form" not in page
            assert "Open in DMW" in page
            assert "Propose a data model change in DMW" in page
            assert MODEL in page
    assert "terms/title" in (output / "config/ui.prop").read_text()
    dataset = template(output, "Template:" + EX + "Dataset")
    assert "semantic-form" not in dataset
    assert "Open form" not in dataset
    assert '<a href="[[this]]" rel="noopener noreferrer">Correct in DMW</a>' in dataset
    assert "Open form" in template(output, "Template:" + PERSON)
    assert "unreviewed" not in template(output, BASE + "forms/" + identifier(PERSON))


def test_coverage_and_controls(release: Path, tmp_path: Path) -> None:
    output = tmp_path / "out"
    build(release, output)
    coverage = json.loads((output / "coverage.json").read_text())
    assert coverage["generator_version"] == version("dmw-researchspace-config")
    assert coverage["publication"] == PUBLICATION
    classes = {row["class"]: row for row in coverage["classes"]}
    assert list(classes) == sorted(classes)
    assert classes[EX + "Dataset"] == {
        "class": EX + "Dataset",
        "label": "Fictional dataset",
        "shape": None,
        "shapes_graph": None,
        "editable_paths": [],
        "read_only_paths": [],
        "route": "dmw",
    }
    for name in ("Factoid", "Participation", "Person"):
        row = classes[EX + name]
        assert row["shape"] == EX + name + "Shape"
        assert row["shapes_graph"] == SHAPES
        assert row["route"] == "dmw-companion-proposal/1"
    assert classes[EX + "Factoid"]["editable_paths"] == [
        {
            "path": EX + "date",
            "kind": "text",
            "datatype": XSD + "date",
            "min": 1,
            "max": 1,
            "label": "Date",
        },
        {
            "path": EX + "participation",
            "kind": "link",
            "class": EX + "Participation",
            "min": 1,
            "max": None,
            "label": "Participation",
        },
    ]
    assert classes[EX + "Participation"]["editable_paths"] == [
        {
            "path": EX + "person",
            "kind": "link",
            "class": PERSON,
            "min": 1,
            "max": 1,
            "label": "Person",
        },
        {
            "path": EX + "role",
            "kind": "choice",
            "values": [f"<{EX}Sender>", f"<{EX}Witness>"],
            "min": 1,
            "max": 1,
            "label": "Role",
        },
    ]
    assert classes[PERSON]["editable_paths"] == [
        {
            "path": EX + "name",
            "kind": "text",
            "datatype": XSD + "string",
            "min": 1,
            "max": 1,
            "label": "Name",
        },
    ]
    assert classes[EX + "Factoid"]["read_only_paths"] == [
        {"path": f"({EX}participation / {EX}person)", "reason": "complex path"}
    ]
    assert classes[PERSON]["read_only_paths"] == [
        {"path": EX + "alternativeName", "reason": "unsupported sh:or"}
    ]
    factoid = template(output, BASE + "forms/" + identifier(EX + "Factoid"))
    assert "semantic-form-text-input" in factoid and "semantic-form-autocomplete-input" in factoid
    fields = json.loads(attribute(factoid, "fields"))
    assert fields[0]["description"] == "The fictional date asserted by this factoid."
    assert fields[1]["maxOccurs"] == "unbound"
    participation = template(output, BASE + "forms/" + identifier(EX + "Participation"))
    assert "semantic-form-select-input" in participation
    fields = json.loads(attribute(participation, "fields"))
    assert fields[0]["range"] == [PERSON]
    assert fields[1]["xsdDatatype"] == XSD + "anyURI"
    assert f"<{EX}Sender>" in fields[1]["valueSetPattern"]
    person = template(output, BASE + "forms/" + identifier(PERSON))
    assert "unsupported sh:or" in person
    assert "Use the name attested" in json.loads(attribute(person, "fields"))[0]["description"]


def test_only_explicit_graphs_are_read_and_no_shapes_means_no_forms(
    release: Path,
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="Model graph is absent or empty"):
        generate(release, FIXTURES / "types.toml", tmp_path, ["urn:absent"], PUBLICATION)
    with pytest.raises(ValueError, match="Shapes graph is absent or empty"):
        build(release, tmp_path, ["urn:absent"])
    output = tmp_path / "out"
    build(release, output, [])
    assert not list((output / "data/templates").glob("*dmw%2Fforms*.html"))
    assert all(
        row["route"] == "dmw"
        for row in json.loads((output / "coverage.json").read_text())["classes"]
    )


def snapshot(output: Path) -> dict[str, bytes]:
    return {
        p.relative_to(output).as_posix(): p.read_bytes() for p in output.rglob("*") if p.is_file()
    }


def test_byte_stability_and_stale_forms_when_shape_disappears(
    release: Path, tmp_path: Path
) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    build(release, first)
    before = snapshot(first)
    build(release, first)
    build(release, second)
    assert before == snapshot(first) == snapshot(second)
    data = Dataset()
    data.parse(release, format="trig")
    data.graph(URIRef(SHAPES)).remove((URIRef(EX + "PersonShape"), RDF.type, SH.NodeShape))
    data.serialize(release, format="trig")
    build(release, first)
    assert not (
        first / "data/templates" / (quote(BASE + "forms/" + identifier(PERSON), safe="") + ".html")
    ).exists()
    assert "Correct in DMW" in template(first, "Template:" + PERSON)
    assert len(list((first / "data/templates").glob("*dmw%2Fforms*.html"))) == 2


def test_nquads_input(release: Path, tmp_path: Path) -> None:
    data = Dataset()
    data.parse(release, format="trig")
    nq = tmp_path / "release.nq"
    data.serialize(nq, format="nquads")
    build(release, tmp_path / "trig")
    build(nq, tmp_path / "nq")
    assert snapshot(tmp_path / "trig") == snapshot(tmp_path / "nq")


@pytest.mark.parametrize(
    "feature", ["node", "qualifiedValueShape", "or", "and", "xone", "not", "sparql"]
)
def test_unsupported_constraints_stay_read_only(
    release: Path,
    tmp_path: Path,
    feature: str,
) -> None:
    content = release.read_text().replace('sh:pattern "^[A-Z]"', f"sh:{feature} []")
    release.write_text(content)
    build(release, tmp_path / "out")
    rows = json.loads((tmp_path / "out/coverage.json").read_text())["classes"]
    person = next(row for row in rows if row["class"] == PERSON)
    assert person["editable_paths"] == []
    assert {"path": EX + "name", "reason": f"unsupported sh:{feature}"} in person["read_only_paths"]
    assert f"unsupported sh:{feature}" in template(
        tmp_path / "out", BASE + "forms/" + identifier(PERSON)
    )


def test_iri_link_without_class_and_literal_choices(release: Path, tmp_path: Path) -> None:
    release.write_text(
        release.read_text()
        .replace("sh:class ex:Person ;", "sh:nodeKind sh:IRI ;")
        .replace("ex:Witness ex:Sender", '"witness" "sender"')
    )
    build(release, tmp_path / "out")
    page = template(tmp_path / "out", BASE + "forms/" + identifier(EX + "Participation"))
    fields = json.loads(attribute(page, "fields"))
    assert fields[0]["xsdDatatype"] == XSD + "anyURI"
    assert "range" not in fields[0]
    assert '"sender"' in fields[1]["valueSetPattern"]


@pytest.mark.parametrize(
    "value", ["relative", "https://", "urn:bad value", "urn:bad>iri", "urn:bad\niri"]
)
@pytest.mark.parametrize("argument", ["publication", "model_graphs", "shapes_graphs", "labels"])
def test_invalid_iris_are_refused(
    release: Path,
    tmp_path: Path,
    value: str,
    argument: str,
) -> None:
    config = FIXTURES / "types.toml"
    if argument == "labels":
        config = tmp_path / "bad.toml"
        config.write_text("label_predicates = " + json.dumps([value]))
    with pytest.raises(ValueError, match="Invalid absolute IRI"):
        generate(
            release,
            config,
            tmp_path / "out",
            [value] if argument == "model_graphs" else [MODEL],
            value if argument == "publication" else PUBLICATION,
            [value] if argument == "shapes_graphs" else [SHAPES],
        )
    assert not (tmp_path / "out").exists()


def test_old_config_and_empty_labels_are_refused(release: Path, tmp_path: Path) -> None:
    config = tmp_path / "bad.toml"
    for content, error in [
        ('editable_types = []\nlabel_predicates = ["urn:label"]', "only label_predicates"),
        ("label_predicates = []", "At least one label"),
    ]:
        config.write_text(content)
        with pytest.raises(ValueError, match=error):
            generate(release, config, tmp_path / "out", [MODEL], PUBLICATION)


@pytest.mark.parametrize(
    "origin",
    [
        "relative",
        "urn:origin",
        "https://fictional.example/path",
        "https://fictional.example?query",
        "https://fictional.example/#f",
    ],
)
def test_invalid_dmw_origins_are_refused(release: Path, tmp_path: Path, origin: str) -> None:
    with pytest.raises(ValueError):
        generate(
            release,
            FIXTURES / "types.toml",
            tmp_path / "out",
            [MODEL],
            PUBLICATION,
            [SHAPES],
            origin,
        )
    assert not (tmp_path / "out").exists()


def test_cli_requires_publication_and_accepts_new_arguments(release: Path, tmp_path: Path) -> None:
    command = [
        sys.executable,
        "-m",
        "dmw_researchspace.generate",
        "--release",
        str(release),
        "--config",
        str(FIXTURES / "types.toml"),
        "--output",
        str(tmp_path / "out"),
        "--model-graph",
        MODEL,
    ]
    missing = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
    assert missing.returncode == 2 and "--publication" in missing.stderr
    invalid = subprocess.run(  # noqa: S603 - fixed module and fictional arguments
        command + ["--publication", "relative"], capture_output=True, text=True, check=False
    )
    assert invalid.returncode == 2 and "Invalid absolute IRI" in invalid.stderr
    subprocess.run(  # noqa: S603 - fixed module and fictional arguments
        command
        + [
            "--publication",
            PUBLICATION,
            "--shapes-graph",
            SHAPES,
            "--shapes-graph",
            SHAPES,
            "--model-graph",
            MODEL,
            "--dmw-origin",
            "https://fictional.example",
        ],
        check=True,
    )
    page = template(tmp_path / "out", "Template:" + EX + "Dataset")
    query = next(html.unescape(q) for q in re.findall("query='([^']*)'", page) if "?dmw" in q)
    result = list(Dataset().query(query.replace("??", f"<{EX}instance-1>")))
    assert isinstance(result[0], ResultRow)
    assert str(result[0][0]) == "https://fictional.example/id/fictional/instance-1"


def test_legacy_reviewed_entrypoint_refuses_missing_publication(tmp_path: Path) -> None:
    # The wrapper is owned by another lane. It must be updated to provide the new inputs.
    sdk = tmp_path / "dmw_tool_sdk.py"
    sdk.write_text(
        f"""
from pathlib import Path
def read_request():
    return {{"inputs": {{"model_graphs": {MODEL!r}}}}}
def input_file(name):
    return Path({str(FIXTURES)!r}) / ("model.trig" if name == "release" else "types.toml")
def output_folder(name):
    return Path({str(tmp_path / "generated")!r})
def derived_data(digest):
    raise AssertionError("Missing publication must not publish derived data")
def write_result(value):
    raise AssertionError("Missing publication must not report success")
"""
    )
    wrapper = Path(__file__).parents[1] / "reviewed-tool.py"
    assert wrapper.read_bytes().startswith(b"# /// dmw-tool\n")
    result = subprocess.run(  # noqa: S603 - fixed entrypoint and fictional SDK
        [
            sys.executable,
            "-c",
            f"import sys,runpy; sys.path.insert(0,{str(tmp_path)!r}); "
            f"runpy.run_path({str(wrapper)!r}, run_name='__main__')",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "A publication IRI is required" in result.stderr
    assert not (tmp_path / "generated").exists()
