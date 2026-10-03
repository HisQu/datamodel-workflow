"""Bounded human CQ decisions over already prepared sources."""

from typing import Literal, Self

from pydantic import Field, model_validator

from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.text_references import TextSha256
from datamodel_workflow.datamodel.design.cq_lineage import CQAction, CQQuestionId
from datamodel_workflow.datamodel.design.proposals import (
    MAX_PROPOSED_QUESTIONS,
    ProposedQuestion,
)


class InputCQSource(FrozenModel):
    kind: Literal["input"]
    port: str = Field(min_length=1, max_length=120)


class CatalogueCQSource(FrozenModel):
    kind: Literal["catalogue"]
    closure_sha256: TextSha256
    module_id: str = Field(min_length=1, max_length=120)
    cq_id: str = Field(min_length=1, max_length=120)


class CQSourceSelection(FrozenModel):
    source: InputCQSource | CatalogueCQSource = Field(discriminator="kind")
    source_question_ids: tuple[CQQuestionId, ...] = Field(
        min_length=1, max_length=MAX_PROPOSED_QUESTIONS
    )


class CQDecisionRequest(FrozenModel):
    operation_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    source_selections: tuple[CQSourceSelection, ...] = Field(
        min_length=1, max_length=MAX_PROPOSED_QUESTIONS
    )
    action: CQAction
    results: tuple[ProposedQuestion, ...] = Field(
        default=(), max_length=MAX_PROPOSED_QUESTIONS
    )
    reason: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def bounded_selection(self) -> Self:
        sources = [selection.source for selection in self.source_selections]
        selected = [
            selection.source_question_ids for selection in self.source_selections
        ]
        if len(set(sources)) != len(sources) or any(
            len(set(ids)) != len(ids) for ids in selected
        ):
            raise ValueError("select each source and source question once")
        if sum(map(len, selected)) > MAX_PROPOSED_QUESTIONS:
            raise ValueError("too many selected source questions")
        if len({question.id for question in self.results}) != len(self.results):
            raise ValueError("result questions must be unique")
        if not self.reason.strip():
            raise ValueError("decision reason must contain text")
        return self
