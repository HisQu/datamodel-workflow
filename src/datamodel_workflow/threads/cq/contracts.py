"""One bounded CQ authoring contract."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.ontology_design.proposals import (
    MAX_PROPOSED_QUESTIONS,
    ProposedQuestion,
)
from datamodel_workflow.core.text_references import TextSha256
from ...generation.saved_artifacts import SavedArtifactSelector


class DraftCQSource(FrozenModel):
    kind: Literal["draft"]
    item_id: str = Field(min_length=1, max_length=120)
    revision: int = Field(strict=True, ge=1)
    stage_id: str = Field(min_length=1, max_length=120)


class SavedArtifactCQSource(FrozenModel):
    """Exact private CQ or plan output from a completed stage, including a pause."""

    kind: Literal["saved_artifact"]
    selector: SavedArtifactSelector


class DecisionCQSource(FrozenModel):
    kind: Literal["decision"]
    item_id: str = Field(min_length=1, max_length=120)


class ThreadDecisionCQSource(FrozenModel):
    kind: Literal["thread_decision"]
    thread_id: str = Field(min_length=1, max_length=120)
    item_id: str = Field(min_length=1, max_length=120)


class IntentCQSource(FrozenModel):
    kind: Literal["intent"]
    item_id: str = Field(min_length=1, max_length=120)


class CatalogueCQSource(FrozenModel):
    kind: Literal["catalogue"]
    closure_sha256: TextSha256
    module_id: str = Field(min_length=1, max_length=120)
    cq_id: str = Field(min_length=1, max_length=120)


CQSource = (
    DraftCQSource
    | SavedArtifactCQSource
    | DecisionCQSource
    | ThreadDecisionCQSource
    | IntentCQSource
    | CatalogueCQSource
)


class CQSourceSelection(FrozenModel):
    source: CQSource = Field(discriminator="kind")
    source_question_ids: tuple[str, ...] = Field(
        strict=False,
        max_length=MAX_PROPOSED_QUESTIONS,
    )


class CQDecisionRequest(FrozenModel):
    operation_id: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    source_selections: tuple[CQSourceSelection, ...] = Field(
        strict=False,
        min_length=1,
        max_length=MAX_PROPOSED_QUESTIONS,
    )
    action: Literal["author", "keep", "reword", "merge", "split", "defer", "retire"]
    results: tuple[ProposedQuestion, ...] = Field(
        default=(),
        strict=False,
        max_length=MAX_PROPOSED_QUESTIONS,
    )
    reason: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def bounded_decision(self) -> Self:
        selections = self.source_selections
        identities = [item.source for item in selections]
        if len(set(identities)) != len(identities):
            raise ValueError("select each CQ source once")
        if (
            sum(len(item.source_question_ids) for item in selections)
            > MAX_PROPOSED_QUESTIONS
        ):
            raise ValueError("too many selected source questions")
        if any(
            len(set(item.source_question_ids)) != len(item.source_question_ids)
            for item in selections
        ):
            raise ValueError("select each source question once per source")
        if self.action == "author":
            if (
                len(selections) != 1
                or not isinstance(identities[0], IntentCQSource)
                or selections[0].source_question_ids
                or not self.results
            ):
                raise ValueError(
                    "author requires one saved intent and resulting questions"
                )
        elif any(isinstance(source, IntentCQSource) for source in identities) or any(
            not item.source_question_ids for item in selections
        ):
            raise ValueError("select questions from each CQ or plan source")
        if len(selections) > 1 and self.action != "merge":
            raise ValueError("only merge may select questions from multiple sources")
        if not self.reason.strip():
            raise ValueError("decision reason must contain text")
        return self
