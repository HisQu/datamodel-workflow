"""Explicit saved inputs selected separately for each cohort member."""

from pydantic import Field

from ..generation.context import FrozenModel
from ..generation.saved_artifacts import SavedArtifactSelector
from .cq.contracts import ThreadDecisionCQSource


class BatchMemberInputs(FrozenModel):
    artifact_inputs: dict[str, SavedArtifactSelector] = Field(default_factory=dict)
    cq_decision: ThreadDecisionCQSource | None = None
