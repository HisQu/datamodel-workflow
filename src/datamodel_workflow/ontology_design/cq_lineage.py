"""Exact CQ consolidation lineage carried by the reusable question result."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.text_references import TextSha256

CQAction = Literal["keep", "reword", "merge", "split", "defer", "retire"]
CQQuestionId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,79}$")]


class CQArtifactOrigin(FrozenModel):
    kind: Literal["artifact"] = "artifact"
    input_port: str = Field(min_length=1, max_length=120)
    artifact: ArtifactRef


class CQCatalogueOrigin(FrozenModel):
    kind: Literal["catalogue"] = "catalogue"
    closure_sha256: TextSha256
    catalogue_sha256: TextSha256
    module_id: str = Field(min_length=1, max_length=120)
    cq_id: CQQuestionId
    revision: str = Field(min_length=1)


class CQDecisionSource(FrozenModel):
    origin: CQArtifactOrigin | CQCatalogueOrigin = Field(discriminator="kind")
    selected_ids: tuple[CQQuestionId, ...] = Field(max_length=100)


class CQLineageLink(FrozenModel):
    source_index: int = Field(ge=0)
    source_question_id: CQQuestionId
    result_question_id: CQQuestionId


class CQConsolidation(FrozenModel):
    operation_id: str = Field(min_length=1, max_length=120)
    action: CQAction
    actor_id: str = Field(min_length=1)
    reason: str = Field(min_length=1, max_length=4000)
    sources: tuple[CQDecisionSource, ...] = Field(min_length=1, max_length=100)
    links: tuple[CQLineageLink, ...] = Field(max_length=10_000)
    status: Literal["unassessed"] = "unassessed"

    @model_validator(mode="after")
    def bounded_sources(self) -> Self:
        if (
            any(not source.selected_ids for source in self.sources)
            or sum(len(source.selected_ids) for source in self.sources) > 100
        ):
            raise ValueError(
                "consolidation needs bounded selected questions from each source"
            )
        if not self.actor_id.strip() or not self.reason.strip():
            raise ValueError("consolidation needs a named actor and reason")
        return self
