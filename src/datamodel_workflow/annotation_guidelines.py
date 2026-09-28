from __future__ import annotations

import logging
import re
from collections.abc import Mapping, Sequence

from rg_ontology_processor import parse_class_names
from rg_ontology_processor.generate_annotation_guidelines import (
    generate_guidelines_from_contents,
)


logger = logging.getLogger(__name__)
LABEL_HEADING_RE = re.compile(r"^\s*####\s+Label:\s*\S+", re.IGNORECASE | re.MULTILINE)


def generate_annotation_guidelines(
    ttl_contents: Mapping[str, str] | Sequence[str] | str,
    relevant_labels_content: str,
) -> str:
    """Generate annotation guidelines from processed ontology file contents."""
    class_names = parse_class_names(relevant_labels_content)
    if not class_names:
        raise ValueError("Relevant annotation label list is empty.")

    normalized_contents: Mapping[str, str] | Sequence[str]
    if isinstance(ttl_contents, str):
        normalized_contents = [ttl_contents]
    else:
        normalized_contents = ttl_contents

    guidelines = generate_guidelines_from_contents(
        normalized_contents,
        class_names=class_names,
    )
    return _require_guidelines_with_labels(guidelines)


def _require_guidelines_with_labels(guidelines: str) -> str:
    if LABEL_HEADING_RE.search(guidelines or ""):
        return guidelines
    raise ValueError("Generated annotation guidelines contain no label headings.")
