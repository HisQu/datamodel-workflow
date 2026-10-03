"""Strict proposals for independently generated model artifacts."""

from __future__ import annotations

from pydantic import Field, model_validator
from typing import Self

from datamodel_workflow.core.reports import Issue
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.datamodel.design.proposals import (
    AssertionEvidence,
    ModelProposal,
    ProposedQuery,
    parse_proposal,
    validate_unique_queries,
)


class TBoxProposal(FrozenModel):
    summary: str = Field(min_length=1, max_length=20_000)
    tbox: str = Field(min_length=1, max_length=200_000)
    tbox_removals_nt: str = Field(default="", max_length=100_000)


class ABoxProposal(FrozenModel):
    summary: str = Field(min_length=1, max_length=20_000)
    abox: str = Field(min_length=1, max_length=200_000)
    evidence: tuple[AssertionEvidence, ...] = Field(default=(), max_length=1_000)


class SHACLProposal(FrozenModel):
    summary: str = Field(min_length=1, max_length=20_000)
    shapes: str = Field(max_length=200_000)
    shape_removals_nt: str = Field(default="", max_length=100_000)


class ModelCompletionProposal(FrozenModel):
    """Only the information still needed after exact RDF parts are bound."""

    summary: str = Field(min_length=1, max_length=20_000)
    queries: tuple[ProposedQuery, ...] = Field(default=(), max_length=100)

    @model_validator(mode="after")
    def unique_queries(self) -> Self:
        validate_unique_queries(self.queries)
        return self


def compose_model_proposal(
    completion: ModelCompletionProposal,
    *,
    tbox: TBoxProposal,
    abox: ABoxProposal,
    shacl: SHACLProposal,
) -> ModelProposal:
    """Carry bound bytes and evidence into the existing full-model checker contract."""
    return ModelProposal(
        summary=completion.summary,
        tbox=tbox.tbox,
        tbox_removals_nt=tbox.tbox_removals_nt,
        abox=abox.abox,
        evidence=abox.evidence,
        shapes=shacl.shapes,
        shape_removals_nt=shacl.shape_removals_nt,
        queries=completion.queries,
    )


def parse_tbox(raw: str) -> tuple[TBoxProposal | None, tuple[Issue, ...]]:
    return parse_proposal(raw, "tbox", TBoxProposal)


def parse_abox(raw: str) -> tuple[ABoxProposal | None, tuple[Issue, ...]]:
    return parse_proposal(raw, "abox", ABoxProposal)


def parse_shacl(raw: str) -> tuple[SHACLProposal | None, tuple[Issue, ...]]:
    return parse_proposal(raw, "shacl", SHACLProposal)


def parse_model_completion(
    raw: str,
) -> tuple[ModelCompletionProposal | None, tuple[Issue, ...]]:
    return parse_proposal(raw, "model", ModelCompletionProposal)
