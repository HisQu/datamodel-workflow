"""One bounded CQ authoring contract and read-only historical decision codecs."""

from __future__ import annotations

import json

from ...errors import IntegrityViolation, stored_data_errors

from collections.abc import Mapping
from typing import Any, Literal, Self

from pydantic import Field, model_validator

from ...generation.context import FrozenModel
from ...generation.stages.modelling import MAX_PROPOSED_QUESTIONS, ProposedQuestion
from ...text_references import TextSha256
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
    DraftCQSource | SavedArtifactCQSource | DecisionCQSource | ThreadDecisionCQSource
    | IntentCQSource | CatalogueCQSource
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


def recorded_decision_request(value: Mapping[str, Any]) -> CQDecisionRequest:
    """Validate immutable saved facts through a normalized view, never a new request."""
    with stored_data_errors():
        payload = dict(value)
        singular = "source" in payload or "source_question_ids" in payload
        if "source_selections" in payload and singular:
            raise IntegrityViolation("saved CQ request mixes source selection formats")
        if "source" in payload:
            payload["source_selections"] = ({
                "source": payload.pop("source"),
                "source_question_ids": payload.pop("source_question_ids", ()),
            },)
        return CQDecisionRequest.model_validate_json(json.dumps(payload))


def decision_sources(body: Mapping[str, Any]) -> tuple[dict[str, Any], ...]:
    """Read ordered saved source snapshots without rewriting legacy history."""
    with stored_data_errors():
        if ("source" in body) == ("sources" in body):
            raise IntegrityViolation("saved CQ decision needs one source snapshot shape")
        raw = body["sources"] if "sources" in body else (body["source"],)
        if (
            not isinstance(raw, (list, tuple))
            or not 1 <= len(raw) <= MAX_PROPOSED_QUESTIONS
            or any(not isinstance(source, Mapping) for source in raw)
        ):
            raise IntegrityViolation("saved CQ decision sources are invalid")
        return tuple(dict(source) for source in raw)
