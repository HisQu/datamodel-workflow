from __future__ import annotations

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


def generate_annotation_guidelines(
    ttl_content: str,
    annotation_label_classes_content: str | None = None,
) -> str:
    """Generate annotation guidelines across ontology-processor API versions."""

    if _generate_with_annotation_labels is not None and annotation_label_classes_content:
        return _generate_with_annotation_labels(
            ttl_content,
            annotation_label_classes_content,
        )

    if annotation_label_classes_content:
        ttl_content = _mark_annotation_labels_in_memory(
            ttl_content,
            annotation_label_classes_content,
        )

    return generate_guidelines_from_string(ttl_content)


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
        return ttl_content

    graph = Graph()
    graph.parse(data=ttl_content, format="turtle")
    annotation_property = ensure_annotation_property(graph)
    mark_annotation_classes(graph, class_names, annotation_property)
    serialized = graph.serialize(format="turtle")
    return serialized.decode("utf-8") if isinstance(serialized, bytes) else serialized
