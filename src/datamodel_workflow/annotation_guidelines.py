from __future__ import annotations

from rg_ontology_processor.generate_annotation_guidelines import (
    generate_guidelines_from_string,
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

    return generate_guidelines_from_string(ttl_content)
