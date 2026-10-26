"""Generate a local ResearchSpace app from explicitly selected release model graphs."""

from __future__ import annotations

import argparse
import json
import tomllib
from importlib.metadata import version
from pathlib import Path
from urllib.parse import quote, urlsplit

from rdflib import OWL, RDF, RDFS, SH, Dataset, Graph, Literal, Namespace, URIRef

from dmw_researchspace.finder import app_base, finder_page
from dmw_researchspace.forms import ClassShape, compile_shape, form_page, iri, text
from dmw_researchspace.forms import identifier as identifier
from dmw_researchspace.labels import DEFAULT_UI_LANGUAGES, Labels
from dmw_researchspace.pages import BASE as BASE
from dmw_researchspace.pages import resource_page
from dmw_researchspace.release_scope import release_scope

PLATFORM = Namespace("http://www.researchspace.org/resource/system/")
CONFIG = Namespace("http://www.researchspace.org/pattern/system/resource_configuration/")
CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")


def write_template(output: Path, resource: str, content: str) -> None:
    path = output / "data/templates" / (quote(resource, safe="") + ".html")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def generate(
    release: Path,
    config: Path,
    output: Path,
    model_graphs: list[str],
    publication: str | None = None,
    shapes_graphs: list[str] | None = None,
    dmw_origin: str | None = None,
    project_key: str | None = None,
    shapes_files: list[tuple[str, Path]] | None = None,
) -> None:
    """`project_key` puts the search page, forms and configurations under the project's
    own IRIs, so several projects' folders compose into one app (`compose.py`).
    `shapes_files` supplies shapes graphs from Turtle or TriG files, each named by its
    IRI, for releases that carry none (M3-9-G2)."""
    base = app_base(project_key)
    if publication is None:
        raise ValueError("A publication IRI is required")
    publication = iri(publication)
    if dmw_origin is not None:
        origin = urlsplit(iri(dmw_origin))
        if (
            origin.scheme not in {"http", "https"}
            or origin.path not in {"", "/"}
            or (origin.query or origin.fragment or origin.username or origin.password)
        ):
            raise ValueError("DMW origin must be an HTTP(S) origin")
        dmw_origin = dmw_origin.rstrip("/")
    model_graphs = sorted({iri(name) for name in model_graphs})
    shapes_graphs = sorted(
        {iri(name) for name in [*(shapes_graphs or []), *(g for g, _ in shapes_files or [])]}
    )
    if not model_graphs:
        raise ValueError("At least one model graph is required")
    settings = tomllib.loads(config.read_text(encoding="utf-8"))
    if "label_predicates" not in settings or set(settings) - {"label_predicates", "ui_languages"}:
        raise ValueError("Configuration accepts only label_predicates and ui_languages")
    predicates = [iri(p) for p in settings["label_predicates"]]
    data = Dataset()
    data.parse(release, format="nquads" if release.suffix == ".nq" else "trig")
    for name, path in shapes_files or []:
        supplied = data.graph(URIRef(iri(name)))
        if len(supplied):
            raise ValueError(f"Supplied shapes graph is already in the release: {name}")
        supplied.parse(path, format="turtle" if path.suffix == ".ttl" else "trig")
    model = Graph()
    for name in model_graphs:
        graph = data.graph(URIRef(iri(name)))
        if len(graph) == 0:
            raise ValueError(f"Model graph is absent or empty: {name}")
        model += graph
    for predicate in sorted(model.subjects(RDFS.subPropertyOf, RDFS.label), key=str):
        if str(predicate) not in predicates:
            predicates.append(iri(str(predicate)))
    languages = settings.get("ui_languages", list(DEFAULT_UI_LANGUAGES))
    if not isinstance(languages, list) or any(not isinstance(tag, str) for tag in languages):
        raise ValueError("ui_languages must be a list of language tags")
    labels = Labels(tuple(predicates), tuple(languages))
    classes = {str(s) for kind in (OWL.Class, RDFS.Class) for s in model.subjects(RDF.type, kind)}
    for node in model.all_nodes():
        if isinstance(node, URIRef):
            iri(str(node))
    shapes: dict[str, ClassShape] = {}
    for name in shapes_graphs:
        shape_graph = data.graph(URIRef(name))
        if len(shape_graph) == 0:
            raise ValueError(f"Shapes graph is absent or empty: {name}")
        for shape_node in shape_graph.subjects(RDF.type, SH.NodeShape):
            if not isinstance(shape_node, URIRef):
                raise ValueError("Reviewed NodeShape must have an IRI")
            for target in shape_graph.objects(shape_node, SH.targetClass):
                if str(target) not in classes:
                    continue
                class_iri = str(target)
                if class_iri in shapes:
                    raise ValueError(f"Several reviewed shapes target class {class_iri}")
                shapes[class_iri] = compile_shape(shape_graph, shape_node, name, model)
    scope = release_scope(data, publication)
    for name in scope.graphs:
        iri(name)
    for name in model_graphs:
        if name not in scope.graphs:
            raise ValueError(f"Configured model graph is not listed in the release: {name}")
    separately_supplied_shapes_graphs = [name for name in shapes_graphs if name not in scope.graphs]
    coverage: list[dict[str, object]] = []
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
        "preferredLabels = "
        + ",".join(f"<{p}>" for p in labels.predicates)
        + "\npreferredLanguages = "
        + ",".join(labels.languages)
        + "\n",
        encoding="utf-8",
    )
    configurations = Dataset()
    finder = base + "Finder"
    write_template(output, finder, finder_page(labels, scope))

    def model_page(term: str) -> str:
        # Ontology terms can have external namespaces. Their DMW resource is the
        # containing module's item-version graph (ID-3), not the ontology's web URL.
        sources = [
            name
            for name in model_graphs
            if any(data.graph(URIRef(name)).triples((URIRef(term), None, None)))
        ]
        return resource_page(labels, scope, model_graphs=sources)

    for type_iri in sorted(classes):
        key = identifier(type_iri)
        config_iri = URIRef(base + "config/" + key)
        graph = configurations.graph(config_iri)
        title = text(model, URIRef(type_iri), (RDFS.label,), type_iri.rsplit("/", 1)[-1])
        shape = shapes.get(type_iri)
        coverage.append(
            {
                "class": type_iri,
                "label": title,
                "shape": shape.shape if shape else None,
                "shapes_graph": shape.graph if shape else None,
                "editable_paths": [field.coverage() for field in shape.editable] if shape else [],
                "read_only_paths": list(shape.read_only) if shape else [],
                "route": "dmw-companion-proposal/1" if shape else "dmw",
            }
        )
        graph.add((config_iri, RDF.type, PLATFORM.resource_configuration))
        graph.add((config_iri, RDFS.label, Literal(str(title) + " configuration")))
        graph.add((config_iri, CONFIG.resource_name, Literal(str(title))))
        graph.add((config_iri, CONFIG.resource_ontology_class, URIRef(type_iri)))
        graph.add((config_iri, CRM.P71i_is_listed_in, PLATFORM.resource_configurations_container))
        graph.add(
            (
                config_iri,
                CONFIG.resource_label_sparql_pattern,
                Literal(scope.pattern(f"?item {labels.path} ?label .")),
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
        if shape is not None:
            form_iri = base + "forms/" + key
            graph.add((config_iri, CONFIG.resource_form, URIRef(form_iri)))
            write_template(output, form_iri, form_page(shape, publication, scope, labels, base))
        # A class is a model term: its page always stays read-only.
        write_template(output, type_iri, model_page(type_iri))
        write_template(
            output,
            "Template:" + type_iri,
            resource_page(
                labels, scope, type_iri if shape else None, dmw_origin=dmw_origin, base=base
            ),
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
        | {finder}
        | {"Template:" + term for term in classes}
        | {base + "forms/" + identifier(term) for term in shapes}
    )
    generated = sorted(quote(term, safe="") + ".html" for term in generated_resources)
    (output / "manifest.json").write_text(
        json.dumps(
            {
                "generated_templates": generated,
                "project_key": project_key,
                "ui_languages": list(labels.languages),
                "model_graphs": model_graphs,
                "shapes_graphs": shapes_graphs,
                "separately_supplied_shapes_graphs": separately_supplied_shapes_graphs,
                "publication": publication,
                "release_graphs": list(scope.graphs),
                "missing_provenance_graphs": scope.missing_provenance(data),
                "classes": len(classes),
                "model_terms": len(terms),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (output / "coverage.json").write_text(
        json.dumps(
            {
                "generator_version": version("dmw-researchspace-config"),
                "publication": publication,
                "separately_supplied_shapes_graphs": separately_supplied_shapes_graphs,
                "classes": coverage,
            },
            indent=2,
            sort_keys=True,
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
    parser.add_argument("--shapes-graph", action="append", default=[])
    parser.add_argument("--publication", required=True)
    parser.add_argument("--dmw-origin")
    parser.add_argument("--project-key")
    parser.add_argument(
        "--shapes-file", nargs=2, action="append", default=[], metavar=("GRAPH", "PATH")
    )
    args = parser.parse_args()
    try:
        generate(
            args.release,
            args.config,
            args.output,
            args.model_graph,
            args.publication,
            args.shapes_graph,
            args.dmw_origin,
            args.project_key,
            [(graph, Path(path)) for graph, path in args.shapes_file],
        )
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
