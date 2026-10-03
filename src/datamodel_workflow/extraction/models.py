"""Pure sourced extraction proposal and checked-result contracts."""

from __future__ import annotations


from pydantic import Field

from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.datamodel.design.proposals import AssertionEvidence


class ExtractionProposal(FrozenModel):
    """A sourced draft contains instance assertions and proof only."""

    summary: str = Field(min_length=1, max_length=20_000)
    abox: str = Field(max_length=200_000)
    evidence: tuple[AssertionEvidence, ...] = Field(max_length=1_000)
