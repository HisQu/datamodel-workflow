from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal

from rdflib import Graph, OWL, RDF, RDFS, URIRef
from rdflib.term import Literal as RDFLiteral
from rg_ontology_processor.mark_annotation_labels import (
    parse_class_names,
    resolve_annotation_classes,
)

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)
from .ontology_defaults import ANNOTATION_RELEVANT_LABELS_PATH

ANNOTATION_LABELS_BRANCH = "main"


def annotation_ontology_graph(
    ontology_contents: Mapping[str, str] | Sequence[str],
) -> Graph:
    """Read each Turtle document independently, preserving its namespace bindings."""
    if isinstance(ontology_contents, str):
        raise TypeError(
            "Ontology contents must be a mapping or sequence of Turtle files."
        )
    contents = (
        ontology_contents.values()
        if isinstance(ontology_contents, Mapping)
        else ontology_contents
    )
    graph = Graph()
    for content in contents:
        graph += Graph().parse(data=content, format="turtle")
    return graph


def _class_identifier(class_iri: URIRef) -> str:
    value = str(class_iri).rstrip("/#")
    return value.rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def _display_label(graph: Graph, class_iri: URIRef, identifier: str) -> str:
    labels = {
        str(label).strip()
        for label in graph.objects(class_iri, RDFS.label)
        if isinstance(label, RDFLiteral)
        and label.language
        and label.language.lower().startswith("en")
        and str(label).strip()
    }
    return (
        min(labels, key=lambda value: (value.casefold(), value))
        if labels
        else identifier
    )


def extract_annotation_label_options(
    ontology_contents: Mapping[str, str] | Sequence[str],
) -> list[dict[str, str]]:
    """Offer each declared class by its exact IRI without selecting any of them."""
    graph = annotation_ontology_graph(ontology_contents)
    classes = {
        class_iri
        for class_iri in graph.subjects(RDF.type, OWL.Class)
        if isinstance(class_iri, URIRef)
    }
    options = [
        {
            "id": str(class_iri),
            "label": _display_label(graph, class_iri, _class_identifier(class_iri)),
            "iri": str(class_iri),
        }
        for class_iri in classes
    ]
    return sorted(
        options,
        key=lambda option: (
            option["label"].casefold(),
            option["id"].casefold(),
            option["id"],
        ),
    )


def parse_relevant_annotation_labels(content: str) -> list[str]:
    """Parse the authored relevant-labels file into ordered unique labels."""
    return list(dict.fromkeys(parse_class_names(content)))


def carried_annotation_labels(
    options: Sequence[Mapping[str, str]], content: str
) -> list[str]:
    """Retain the authored selection only where it still resolves unambiguously."""
    graph = _option_class_graph(options)
    selected: list[str] = []
    for label in parse_relevant_annotation_labels(content):
        try:
            selected.extend(_resolve_selected_classes(graph, [label]))
        except InvalidRequest:
            continue
    return list(dict.fromkeys(selected))


def _option_class_graph(options: Sequence[Mapping[str, str]]) -> Graph:
    graph = Graph()
    for option in options:
        graph.add((URIRef(option["iri"]), RDF.type, OWL.Class))
    return graph


def _resolve_selected_classes(graph: Graph, labels: list[str]) -> list[str]:
    try:
        resolved, missing = resolve_annotation_classes(graph, labels)
    except ValueError:
        raise InvalidRequest(
            "Annotation labels contain ambiguous class identifiers; use exact IRIs.",
            code="annotation.labels.ambiguous_identifier",
        ) from None
    if missing:
        raise InvalidRequest(
            "Annotation labels contain unknown class identifiers.",
            code="annotation.labels.unknown_identifier",
        )
    return list(dict.fromkeys(str(class_iri) for _, class_iri in resolved))


def resolve_annotation_label_selection(
    ontology_contents: Mapping[str, str] | Sequence[str],
    annotation_labels: Sequence[str] | None,
    *,
    existing_content: str | None = None,
) -> tuple[list[str], str]:
    """Validate an authored selection, or carry the existing reviewed selection."""
    options = extract_annotation_label_options(ontology_contents)
    if annotation_labels is None:
        if existing_content is None:
            raise InvalidRequest(
                "Annotation labels must be explicitly selected.",
                code="annotation.labels.selection_required",
            )
        selected = carried_annotation_labels(options, existing_content)
    else:
        if isinstance(annotation_labels, str):
            raise InvalidRequest(
                "Annotation labels must be a list of class identifiers.",
                code="annotation.labels.list_required",
            )
        labels = list(dict.fromkeys(annotation_labels))
        if any(not label or label.strip() != label for label in labels):
            raise InvalidRequest(
                "Annotation labels must contain non-empty class identifiers.",
                code="annotation.labels.invalid_identifier",
            )
        selected = _resolve_selected_classes(_option_class_graph(options), labels)
    if not selected:
        raise InvalidRequest(
            "At least one annotation label must be selected.",
            code="annotation.labels.empty_selection",
        )
    return selected, "\n".join(selected) + "\n"


def get_relevant_annotation_labels_from_github(
    *,
    ref_type: Literal["branch", "tag", "commit"] = "branch",
    ref_name: str = ANNOTATION_LABELS_BRANCH,
) -> dict[str, object]:
    """Load labels from the same selected source revision as the guidelines."""
    from . import github_io

    content, commit_sha, blob_sha = github_io.read_github_file_at_ref(
        github_io.ONTOLOGY_REPO_NAME,
        ANNOTATION_RELEVANT_LABELS_PATH,
        ref_type=ref_type,
        ref_name=ref_name,
    )
    with stored_data_errors():
        labels = parse_relevant_annotation_labels(content)
    if not labels:
        raise IntegrityViolation("Annotation label list is empty.")
    return {
        "labels": labels,
        "content": content,
        "source": {
            "repo": f"{github_io.REPO_OWNER}/{github_io.ONTOLOGY_REPO_NAME}",
            "path": ANNOTATION_RELEVANT_LABELS_PATH,
            "ref": ref_name,
            "ref_type": ref_type,
            "commit_sha": commit_sha,
            "blob_sha": blob_sha,
            "sha": blob_sha,
        },
    }
