"""Exact consumed guideline revisions and pure lookup of their frozen text."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any, Self

from pydantic import model_validator
from ..core.models import FrozenModel
from ..core.content_hash import json_sha256, utf8_sha256
from ..core.text_references import TextSha256
from datamodel_workflow.datamodel.snapshots.models import ManifestSource


class GuidelinesContext(FrozenModel):
    allowed_labels: tuple[str, ...] = ()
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
            }
        )

    @model_validator(mode="after")
    def exact_revision(self) -> Self:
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
