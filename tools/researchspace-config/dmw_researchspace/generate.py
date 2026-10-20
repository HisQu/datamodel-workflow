"""Generate a local ResearchSpace app from explicitly selected release model graphs."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import shutil
import tomllib
from pathlib import Path
from urllib.parse import quote, urlsplit

from rdflib import OWL, RDF, RDFS, Dataset, Graph, Literal, Namespace, URIRef

PLATFORM = Namespace("http://www.researchspace.org/resource/system/")
CONFIG = Namespace("http://www.researchspace.org/pattern/system/resource_configuration/")
CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
BASE = "http://www.researchspace.org/resource/dmw/"


def iri(value: str) -> str:
    if not urlsplit(value).scheme or any(c in value for c in '<>"{}|^`\\ \n\r\t'):
        raise ValueError(f"Invalid absolute IRI: {value!r}")
    return value


def identifier(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:16]


def write_template(output: Path, resource: str, content: str) -> None:
    path = output / "data/templates" / (quote(resource, safe="") + ".html")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def resource_page(
    labels: list[str], type_iri: str | None = None, *, model_graphs: list[str] | None = None
) -> str:
    path = "|".join(f"<{iri(p)}>" for p in labels)
    form = ""
    if type_iri is not None:
        form = (
            f'<semantic-link iri="{BASE}forms/{identifier(type_iri)}" '
            'urlqueryparam-subject="[[this]]">Open form</semantic-link>'
        )
    backlinks = '<a href="[[this]]" rel="noopener noreferrer">Open in DMW: [[this]]</a>'
    if model_graphs:
        backlinks = "\n".join(
            f'<a href="{html.escape(name, quote=True)}">Open in DMW: {html.escape(name)}</a>'
            for name in model_graphs
        )
    return f"""<div class="page__body">
<h1><mp-label iri="[[this]]"></mp-label></h1>
<code>[[this]]</code>
{backlinks}
<semantic-table query='SELECT ?label WHERE {{ ?? {path} ?label }}'></semantic-table>
<semantic-table query='SELECT ?property ?value ?graph WHERE {{
 GRAPH ?graph {{ ?? ?property ?value }} }}'></semantic-table>
{form}
</div>"""


def form_page(type_iri: str, label_predicate: str, model: Graph) -> str:
    fields = [
        {
            "id": "label",
            "label": "Label",
            "xsdDatatype": "http://www.w3.org/2001/XMLSchema#string",
            "selectPattern": f"SELECT ?value WHERE {{ $subject <{label_predicate}> ?value }}",
            "insertPattern": f"INSERT {{ $subject <{label_predicate}> $value }} WHERE {{}}",
            "deletePattern": f"DELETE {{ $subject <{label_predicate}> $value }} WHERE {{}}",
        }
    ]
    for predicate in sorted(model.subjects(RDFS.domain, URIRef(type_iri)), key=str):
        datatype = model.value(predicate, RDFS.range)
        if str(datatype).startswith("http://www.w3.org/2001/XMLSchema#"):
            fields.append(
                {
                    "id": identifier(str(predicate)),
                    "label": str(model.value(predicate, RDFS.label) or predicate),
                    "xsdDatatype": str(datatype),
                    "selectPattern": f"SELECT ?value WHERE {{ $subject <{predicate}> ?value }}",
                    "insertPattern": f"INSERT {{ $subject <{predicate}> $value }} WHERE {{}}",
                    "deletePattern": f"DELETE {{ $subject <{predicate}> $value }} WHERE {{}}",
                }
            )
    controls = "\n".join(
        f'<semantic-form-text-input for="{field["id"]}"></semantic-form-text-input>'
        for field in fields
    )
    # These are provisional fixture forms. They cannot change any model/release graph.
    persistence = {
        "type": "sparql",
        "targetGraphIri": BASE + "edits",
        "targetInsertGraphIri": BASE + "edits",
    }
    return f"""<h1>Edit label</h1>
<p>Provisional local form. Corrections still need the DMW review Workflow.</p>
<semantic-form subject='[[urlParam "subject"]]'
 fields='{html.escape(json.dumps(fields), quote=True)}'
 persistence='{html.escape(json.dumps(persistence), quote=True)}'>
{controls}
<button name="submit" class="btn btn-primary">Save</button>
</semantic-form>"""


def generate(release: Path, config: Path, output: Path, model_graphs: list[str]) -> None:
    settings = tomllib.loads(config.read_text(encoding="utf-8"))
    types = [iri(t) for t in settings["editable_types"]]
    labels = [iri(p) for p in settings["label_predicates"]]
    if not labels:
        raise ValueError("At least one label predicate is required")
    data = Dataset()
    data.parse(release, format="nquads" if release.suffix == ".nq" else "trig")
    model = Graph()
    for name in model_graphs:
        graph = data.graph(URIRef(iri(name)))
        if len(graph) == 0:
            raise ValueError(f"Model graph is absent or empty: {name}")
        model += graph
    for predicate in sorted(model.subjects(RDFS.subPropertyOf, RDFS.label), key=str):
        if str(predicate) not in labels:
            labels.append(iri(str(predicate)))
    classes = {str(s) for kind in (OWL.Class, RDFS.Class) for s in model.subjects(RDF.type, kind)}
    if not set(types) <= classes:
        raise ValueError("Every editable type must be a class in the selected model graphs")
    output.mkdir(parents=True, exist_ok=True)
    previous = output / "manifest.json"
    if previous.exists():
        for filename in json.loads(previous.read_text(encoding="utf-8")).get(
            "generated_templates", []
        ):
            if Path(filename).name != filename or not filename.endswith(".html"):
                raise ValueError("Unsafe generated template name")
            (output / "data/templates" / filename).unlink(missing_ok=True)
    (output / "config").mkdir(exist_ok=True)
    (output / "config/ui.prop").write_text(
        "preferredLabels = " + ",".join(f"<{p}>" for p in labels) + "\n", encoding="utf-8"
    )
    configurations = Dataset()

    def model_page(term: str) -> str:
        # Ontology terms can have external namespaces. Their DMW resource is the
        # containing module's item-version graph (ID-3), not the ontology's web URL.
        sources = [
            name
            for name in model_graphs
            if any(data.graph(URIRef(name)).triples((URIRef(term), None, None)))
        ]
        return resource_page(labels, model_graphs=sources)

    for type_iri in sorted(classes):
        key = identifier(type_iri)
        config_iri = URIRef(BASE + "config/" + key)
        graph = configurations.graph(config_iri)
        title = model.value(URIRef(type_iri), RDFS.label) or Literal(type_iri.rsplit("/", 1)[-1])
        graph.add((config_iri, RDF.type, PLATFORM.resource_configuration))
        graph.add((config_iri, RDFS.label, Literal(str(title) + " configuration")))
        graph.add((config_iri, CONFIG.resource_name, Literal(str(title))))
        graph.add((config_iri, CONFIG.resource_ontology_class, URIRef(type_iri)))
        graph.add((config_iri, CRM.P71i_is_listed_in, PLATFORM.resource_configurations_container))
        graph.add(
            (
                config_iri,
                CONFIG.resource_label_sparql_pattern,
                Literal("?item " + "|".join(f"<{p}>" for p in labels) + " ?label ."),
            )
        )
        graph.add((config_iri, CONFIG.resource_card_icon, Literal("description")))
        graph.add(
            (
                config_iri,
                CONFIG.resource_search_view_type,
                URIRef(str(PLATFORM) + "vocab/search_view_type/list"),
            )
        )
        column = URIRef(str(config_iri) + "/column/1")
        graph.add((config_iri, CONFIG.resource_search_listView_column, column))
        column_config = Namespace(
            "http://www.researchspace.org/pattern/system/resource_search_listView_column/"
        )
        graph.add((column, column_config.order, Literal("1")))
        graph.add((column, column_config.title, Literal("Label")))
        navigation = URIRef(str(config_iri) + "/navigation")
        graph.add((navigation, RDF.type, PLATFORM.FinderNavigationItem))
        graph.add((navigation, CRM.P67_refers_to, config_iri))
        graph.add(
            (
                navigation,
                CRM.P71i_is_listed_in,
                URIRef(
                    str(PLATFORM) + "resource_configurations_container/data/Finder/navigation_menu"
                ),
            )
        )
        graph.add(
            (
                navigation,
                URIRef(
                    "http://www.researchspace.org/pattern/system/navigation_item/menu_section_type"
                ),
                URIRef(str(PLATFORM) + "vocab/navigation_menu_section/favourites"),
            )
        )
        if type_iri in types:
            form_iri = BASE + "forms/" + key
            graph.add((config_iri, CONFIG.resource_form, URIRef(form_iri)))
            write_template(output, form_iri, form_page(type_iri, labels[0], model))
        # A class is a model term: its page always stays read-only.
        write_template(output, type_iri, model_page(type_iri))
        write_template(
            output,
            "Template:" + type_iri,
            resource_page(labels, type_iri if type_iri in types else None),
        )
    terms = {str(s) for s in model.subjects() if isinstance(s, URIRef)}
    for term in sorted(terms - classes):
        write_template(output, term, model_page(term))
    lines: dict[str, list[str]] = {}
    for subject, predicate, obj, graph_name in configurations.quads():
        lines.setdefault(str(graph_name), []).append(
            f"  {subject.n3()} {predicate.n3()} {obj.n3()} .\n"
        )
    (output / "configurations.trig").write_text(
        "".join(
            f"<{name}> {{\n{''.join(sorted(triples))}}}\n"
            for name, triples in sorted(lines.items())
        ),
        encoding="utf-8",
    )
    generated_resources = (
        terms
        | {"Template:" + term for term in classes}
        | {BASE + "forms/" + identifier(term) for term in types}
    )
    generated = sorted(quote(term, safe="") + ".html" for term in generated_resources)
    # App overrides take precedence over the bundled default/system apps.
    source = Path(__file__).parent / "search"
    for app in ("default", "system", "help"):
        if (source / app).exists():
            shutil.copytree(source / app, output, dirs_exist_ok=True)
    (output / "manifest.json").write_text(
        json.dumps(
            {
                "generated_templates": generated,
                "model_graphs": model_graphs,
                "editable_types": types,
                "classes": len(classes),
                "model_terms": len(terms),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model-graph", action="append", required=True)
    args = parser.parse_args()
    generate(args.release, args.config, args.output, args.model_graph)


if __name__ == "__main__":
    main()
