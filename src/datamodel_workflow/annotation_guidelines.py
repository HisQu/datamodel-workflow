from __future__ import annotations

import logging
import re

from rdflib import Graph
from rg_ontology_processor.generate_annotation_guidelines import (
    generate_guidelines_from_string,
)
from rg_ontology_processor.mark_annotation_labels import (
    ensure_annotation_property,
    mark_annotation_classes,
)

try:
    from rg_ontology_processor.generate_annotation_guidelines import (
        generate_guidelines_with_annotation_labels as _generate_with_annotation_labels,
    )
except ImportError:
    _generate_with_annotation_labels = None


logger = logging.getLogger(__name__)
LABEL_HEADING_RE = re.compile(r"^\s*####\s+Label:\s*\S+", re.IGNORECASE | re.MULTILINE)


def generate_annotation_guidelines(
    ttl_content: str,
    annotation_label_classes_content: str | None = None,
) -> str:
    """Generate guidelines while enforcing the configured annotation labels.

    The ontology processor has supported two APIs. This adapter validates the
    class list before selecting either API so both variants fail consistently
    when the configured labels are empty or absent from the ontology.

    :param ttl_content: Ontology serialized as Turtle.
    :param annotation_label_classes_content: Newline-separated local class names.
    :return: Markdown guidelines containing at least one label heading.
    """

    if annotation_label_classes_content is not None:
        marked_ttl_content = _mark_annotation_labels_in_memory(
            ttl_content,
            annotation_label_classes_content,
        )
        if _generate_with_annotation_labels is not None:
            guidelines = _generate_with_annotation_labels(
                ttl_content,
                annotation_label_classes_content,
            )
            return _require_guidelines_with_labels(guidelines)

        logger.info(
            "Ontology processor has no direct annotation-label guideline API; "
            "using the in-memory annotation labels for guideline generation."
        )
        ttl_content = marked_ttl_content

    guidelines = generate_guidelines_from_string(ttl_content)
    return _require_guidelines_with_labels(guidelines)


def _parse_annotation_label_class_names(content: str) -> list[str]:
    class_names: list[str] = []
    for raw_line in content.splitlines():
        value = raw_line.strip().lstrip("\ufeff")
        if not value or value.startswith("#"):
            continue
        class_names.append(value)
    return class_names


def _mark_annotation_labels_in_memory(
    ttl_content: str,
    annotation_label_classes_content: str,
) -> str:
    class_names = _parse_annotation_label_class_names(annotation_label_classes_content)
    if not class_names:
        raise ValueError("Annotation label class list is empty.")

    graph = Graph()
    graph.parse(data=ttl_content, format="turtle")
    annotation_property = ensure_annotation_property(graph)
    marked, missing = mark_annotation_classes(graph, class_names, annotation_property)
    if missing:
        logger.warning(
            "Annotation label classes not found in ontology: %s",
            ", ".join(missing[:20]),
        )
    if not marked:
        raise ValueError(
            "None of the configured annotation label classes exist in the ontology."
        )

    serialized = graph.serialize(format="turtle")
    return serialized.decode("utf-8") if isinstance(serialized, bytes) else serialized


def _require_guidelines_with_labels(guidelines: str) -> str:
    if LABEL_HEADING_RE.search(guidelines or ""):
        return guidelines
    raise ValueError("Generated annotation guidelines contain no label headings.")
