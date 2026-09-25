from __future__ import annotations

import re

from rg_ontology_processor.generate_annotation_guidelines import (  # type: ignore[import-untyped]
    generate_guidelines_from_string,
    generate_guidelines_with_annotation_labels,
)

LABEL_HEADING_RE = re.compile(r"^\s*####\s+Label:\s*\S+", re.IGNORECASE | re.MULTILINE)


def generate_annotation_guidelines(
    ttl_content: str,
    annotation_label_classes_content: str | None = None,
    *,
    intro: str | None = None,
    outro: str | None = None,
    definition_predicates: tuple[str, ...] | None = None,
) -> str:
    """Render selected labels with their exact class identity, when provided."""
    guidelines: str
    if annotation_label_classes_content is None:
        if intro is not None or outro is not None or definition_predicates is not None:
            raise ValueError("Custom guideline options require a class list")
        guidelines = generate_guidelines_from_string(ttl_content)
    else:
        guidelines = generate_guidelines_with_annotation_labels(
            ttl_content, annotation_label_classes_content,
            intro=intro, outro=outro,
            definition_predicates=definition_predicates,
        )
    if LABEL_HEADING_RE.search(guidelines or ""):
        return guidelines
    raise ValueError("Generated annotation guidelines contain no label headings.")
