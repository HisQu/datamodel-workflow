"""Authored recipe scope over existing source identities; never an access grant."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.text_references import DocumentRef, ReferenceId


class RecipeCorpus(BaseModel):
    """One explicitly named project and corpus already present in source references."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    project_id: ReferenceId
    corpus_id: ReferenceId


class RecipeApplicability(BaseModel):
    """Manual selection may use only these corpora; absence leaves scope unrestricted."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    # Authored YAML supplies an array; scope identifiers retain strict string types.
    corpora: tuple[RecipeCorpus, ...] = Field(min_length=1, strict=False)

    @model_validator(mode="after")
    def distinct_corpora(self) -> Self:
        scopes = [(item.project_id, item.corpus_id) for item in self.corpora]
        if len(scopes) != len(set(scopes)):
            raise ValueError("Recipe applicability must not repeat a corpus")
        return self


def require_applicable_sources(
    applicability: RecipeApplicability | None,
    documents: Iterable[DocumentRef],
) -> None:
    """Check each selected primary source before preparation can become executable."""
    if applicability is None:
        return
    allowed = {(item.project_id, item.corpus_id) for item in applicability.corpora}
    selected = tuple(documents)
    if not selected or any(
        (item.project_id, item.corpus_id) not in allowed for item in selected
    ):
        raise InvalidRequest(
            "The selected sources are outside this recipe's corpus applicability.",
            code="recipe.corpus_not_applicable",
        )
