from __future__ import annotations

from collections.abc import Mapping, Sequence

from rdflib import Graph, OWL, RDF, RDFS, URIRef
from rdflib.term import Literal

from .github_io import (
    ANNOTATION_RELEVANT_LABELS_PATH,
    ONTOLOGY_REPO_NAME,
    REPO_OWNER,
    _get_file_from_branch,
)

ANNOTATION_LABELS_BRANCH = "main"


def extract_annotation_label_options(
    ontology_contents: Mapping[str, str] | Sequence[str],
) -> list[dict[str, str]]:
    """Extract selectable annotation labels from one or more ontology files.

    Each option contains the stable local class identifier used by the existing
    labellist format, the full class IRI, and an English display label. Classes
    without an English ``rdfs:label`` use their identifier as the display label.
    Identifiers that are ambiguous across class IRIs are omitted because the
    guideline processor cannot resolve those identifiers unambiguously.
    """

    if isinstance(ontology_contents, str):
        raise TypeError("Ontology contents must be a mapping or sequence of Turtle files.")

    if isinstance(ontology_contents, Mapping):
        content_items = list(ontology_contents.items())
    else:
        content_items = [
            (str(index), content) for index, content in enumerate(ontology_contents)
        ]
    graph = Graph()
    for source, content in content_items:
        try:
            graph.parse(data=content, format="turtle")
        except Exception as exc:
            raise ValueError(
                f"Invalid Turtle content for ontology file '{source}': {exc}"
            ) from exc

    classes = {
        subject
        for subject in graph.subjects(RDF.type, OWL.Class)
        if isinstance(subject, URIRef)
    }
    identifiers_by_iri = {
        class_iri: _class_identifier(class_iri) for class_iri in classes
    }
    iris_by_identifier: dict[str, set[URIRef]] = {}
    for class_iri, identifier in identifiers_by_iri.items():
        iris_by_identifier.setdefault(identifier, set()).add(class_iri)

    options: list[dict[str, str]] = []
    for identifier, iris in iris_by_identifier.items():
        if not identifier or len(iris) != 1:
            continue
        class_iri = next(iter(iris))
        english_labels = sorted(
            {
                str(label).strip()
                for label in graph.objects(class_iri, RDFS.label)
                if isinstance(label, Literal)
                and label.language
                and label.language.lower().startswith("de") # if we later want to change language to german, do it here
                and str(label).strip()
            },
            key=str.casefold,
        )
        options.append(
            {
                "id": identifier,
                "label": english_labels[0] if english_labels else identifier,
                "iri": str(class_iri),
            }
        )

    return sorted(
        options,
        key=lambda option: (option["label"].casefold(), option["id"].casefold()),
    )


def _class_identifier(class_iri: URIRef) -> str:
    """Return the same local-name identifier used by guideline generation."""

    value = str(class_iri).rstrip("/#")
    return value.rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def parse_relevant_annotation_labels(content: str) -> list[str]:
    """Parse the GitHub relevant-labels.md file into ordered unique labels."""

    labels: list[str] = []
    seen: set[str] = set()
    for raw_line in content.splitlines():
        line = raw_line.strip().lstrip("\ufeff")
        if not line or line.startswith("#"):
            continue

        for label in line.split():
            if label in seen:
                continue
            seen.add(label)
            labels.append(label)

    return labels


def get_relevant_annotation_labels_from_github(
    branch: str = ANNOTATION_LABELS_BRANCH,
) -> dict:
    """Fetch current annotation labels from a GitHub branch.

    Historical tag lookup is handled by the corresponding route.
    """

    content, blob_sha = _get_file_from_branch(
        ONTOLOGY_REPO_NAME,
        ANNOTATION_RELEVANT_LABELS_PATH,
        branch,
    )
    labels = parse_relevant_annotation_labels(content)
    if not labels:
        raise ValueError("Annotation label list is empty.")

    return {
        "labels": labels,
        "source": {
            "repo": f"{REPO_OWNER}/{ONTOLOGY_REPO_NAME}",
            "path": ANNOTATION_RELEVANT_LABELS_PATH,
            "ref": branch,
            "sha": blob_sha,
        },
    }
