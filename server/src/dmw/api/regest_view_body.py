"""The served regest view (`dmw-regest-view/2`, document-view.md §1 "Recorded data"): the body
`GET …/knowledge-data/regest-view` answers and `dmw-regest-view` writes for a Turtle file (M4 P7).
Here, below both, so each reads one contract and one triple limit (api-support-route-boundary)."""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from dmw.data import RegestDocument, RegestIndividual, RegestResult, RegestSource, RegestTerm

MAXIMUM_REGEST_TRIPLES = 100_000
REGEST_VIEW_FORMAT: Final = "dmw-regest-view/2"


class RegestViewBody(BaseModel):
    """D's `RegestView`, named by its format (document-view.md §1 "Recorded data")."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    format: Literal["dmw-regest-view/2"] = Field(default=REGEST_VIEW_FORMAT)
    document: RegestDocument
    parts: tuple[RegestSource, ...] = Field(description="The document's text, part by part.")
    results: tuple[RegestResult, ...]
    individuals: tuple[RegestIndividual, ...] = Field(
        description="Each view's individuals, in the order their first words come in the text; "
        "a key a row names that is not here is an individual the data only names."
    )
    terms: tuple[RegestTerm, ...] = Field(
        description="Each class and property used, in the data-model version that reads it."
    )
