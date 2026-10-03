"""Exact consumed guideline revisions and pure lookup of their frozen text."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Self

from pydantic import Field, model_validator
from ..core.models import FrozenModel
from ..core.content_hash import json_sha256, utf8_sha256
from ..core.text_references import TextSha256
from datamodel_workflow.datamodel.snapshots.models import ManifestSource
from .parsing import guideline_heading
from .label_selection import resolve_annotation_label_selection
from ..core.errors import InvalidRequest


def explicit_label_classes(text: str) -> dict[str, str]:
    """Read only authored Class IRI entries inside their declared label section."""
    bindings: dict[str, str] = {}
    label = None
    for line in text.splitlines():
        selected = guideline_heading(line, "#### Label:")
        if selected:
            label = selected
        elif re.match(r"^#{1,4}\s", line.strip()):
            label = None
        if not line.strip().startswith("* **Class IRI:**"):
            continue
        entry = re.fullmatch(
            r"\* \*\*Class IRI:\*\*\s+`([A-Za-z][A-Za-z0-9+.-]*:[^\s`]+)`",
            line.strip(),
        )
        if label is None or entry is None:
            raise InvalidRequest(
                "Class IRI metadata needs an exact IRI and label section.",
                code="annotation.guidelines.label_class_unknown",
            )
        iri = entry.group(1)
        if label in bindings and bindings[label] != iri:
            raise InvalidRequest(
                "An annotation label refers to different classes.",
                code="annotation.guidelines.label_class_ambiguous",
            )
        bindings[label] = iri
    return bindings


def guideline_label_classes(
    text: str, ontology_contents: Mapping[str, str] | Sequence[str]
) -> dict[str, str]:
    """Validate explicit bindings against the resolved snapshot's declared classes."""
    bindings = explicit_label_classes(text)
    if bindings:
        try:
            resolve_annotation_label_selection(
                ontology_contents, tuple(bindings.values())
            )
        except InvalidRequest:
            raise InvalidRequest(
                "A guideline Class IRI is not a declared snapshot class.",
                code="annotation.guidelines.label_class_unknown",
            ) from None
    return bindings


class GuidelinesContext(FrozenModel):
    allowed_labels: tuple[str, ...] = ()
    label_classes: dict[str, str] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    category_names: tuple[str, ...] = ()
    text: str = ""
    sources: tuple[ManifestSource, ...] = ()
    revision_sha256: TextSha256 | None = None

    def revision_identity(self) -> str | None:
        if not self.text or not self.sources:
            return None
        return json_sha256(
            {
                "sources": [source.model_dump(mode="json") for source in self.sources],
                "text_sha256": utf8_sha256(self.text),
                **({"label_classes": self.label_classes} if self.label_classes else {}),
            }
        )

    @model_validator(mode="after")
    def exact_revision(self) -> Self:
        if self.label_classes and (
            self.label_classes != explicit_label_classes(self.text)
            or set(self.label_classes) - set(self.allowed_labels)
        ):
            raise ValueError("Label classes differ from explicit guideline metadata.")
        identity = self.revision_identity()
        if self.revision_sha256 is None:
            object.__setattr__(self, "revision_sha256", identity)
        elif self.revision_sha256 != identity:
            raise ValueError(
                "Guideline revision differs from its consumed text and sources"
            )
        return self


def guideline_lookup(
    query: str,
    limit: int,
    guidelines: GuidelinesContext | None,
    clip: Callable[[str, int], dict[str, Any]],
    max_characters: int,
) -> dict[str, Any]:
    if guidelines is None or guidelines.revision_sha256 is None:
        return {"available": False, "reason": "guideline_revision_unavailable"}
    words = query.casefold().split()
    sections = [
        (sum(word in match.group().casefold() for word in words), match)
        for match in re.finditer(r"\S.*?(?=\n\s*\n|\Z)", guidelines.text, re.DOTALL)
    ]
    ranked = sorted(
        (item for item in sections if item[0]),
        key=lambda item: (-item[0], item[1].start()),
    )
    return {
        "available": True,
        "revision_sha256": guidelines.revision_sha256,
        "sources": [source.model_dump(mode="json") for source in guidelines.sources],
        "sections": [
            {
                "start": match.start(),
                "end": min(match.end(), match.start() + max_characters),
                **clip(match.group(), max_characters),
            }
            for _, match in ranked[:limit]
        ],
        "omitted": max(0, len(ranked) - limit),
    }
