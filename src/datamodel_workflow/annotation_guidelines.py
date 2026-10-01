from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from rg_ontology_processor.generate_annotation_guidelines import (
    generate_guidelines_from_contents,
)

from .annotation_labels import (
    parse_relevant_annotation_labels,
    resolve_annotation_label_selection,
)
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

LABEL_HEADING_RE = re.compile(r"^\s*####\s+Label:\s*\S+", re.IGNORECASE | re.MULTILINE)


def generate_annotation_guidelines(
    ttl_content: Mapping[str, str] | Sequence[str] | str,
    annotation_label_classes_content: str | None = None,
    *,
    intro: str | None = None,
    outro: str | None = None,
    definition_predicates: tuple[str, ...] | None = None,
) -> str:
    """Render the authored selection across modules with its exact class identity."""
    if annotation_label_classes_content is None and (
        intro is not None or outro is not None or definition_predicates is not None
    ):
        raise InvalidRequest(
            "Custom guideline options require a class list",
            code="annotation.guidelines.class_list_required",
        )
    contents = [ttl_content] if isinstance(ttl_content, str) else ttl_content
    if annotation_label_classes_content is not None:
        _, annotation_label_classes_content = resolve_annotation_label_selection(
            contents,
            parse_relevant_annotation_labels(annotation_label_classes_content),
        )
    guidelines = generate_guidelines_from_contents(
        contents,
        annotation_label_classes_content=annotation_label_classes_content,
        intro=intro,
        outro=outro,
        definition_predicates=definition_predicates,
    )
    if not isinstance(guidelines, str):
        raise IntegrityViolation("The guideline renderer must return text.")
    if LABEL_HEADING_RE.search(guidelines or ""):
        return guidelines
    raise InvalidRequest(
        "Generated annotation guidelines contain no label headings.",
        code="annotation.guidelines.labels_required",
    )
