"""Explicit human CQ outcomes shared by publication and extraction review."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pyparsing import ParseException

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    ExpectedAnswer,
    RdfTerm,
)
from datamodel_workflow.datamodel.validation.cq import readonly_query_details


class CQReviewIdentity(BaseModel):
    """Recorded authority facts, independent of executable query details."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    origin: str | None = None
    revision: str | None = None
    reviewed_revision: str | None = None
    status: Literal["unknown", "unreviewed", "reviewed"] = "unknown"
    artifact: ArtifactRef | None = None


class CQReviewQuestion(CQReviewIdentity):
    """Exact query to assess for a new source; fixture answers confer no new oracle."""

    question_id: str
    question: str
    scope: str
    query: str
    query_kind: Literal["ASK", "SELECT", "unsupported"]
    variables: tuple[str, ...]


def query_details(
    query: str,
) -> tuple[Literal["ASK", "SELECT", "unsupported"], list[str]]:
    try:
        kind, variables = readonly_query_details(query)
    except (ParseException, ValueError, TypeError):
        return "unsupported", []
    return kind, list(variables)


def question_view(
    question_id: str,
    question: str,
    scope: str,
    query: str,
    *,
    identity: CQReviewIdentity | None = None,
) -> CQReviewQuestion:
    kind, variables = query_details(query)
    return CQReviewQuestion(
        question_id=question_id,
        question=question,
        scope=scope,
        query=query,
        query_kind=kind,
        variables=tuple(variables),
        **(identity or CQReviewIdentity()).model_dump(),
    )


def cq_review_questions(
    questions: tuple[CompetencyQuestion, ...],
) -> list[CQReviewQuestion]:
    return [
        question_view(
            cq.cq_id,
            cq.question,
            cq.scope,
            cq.query or "",
            identity=CQReviewIdentity(
                origin=cq.origin,
                revision=cq.revision,
                reviewed_revision=cq.reviewed_revision,
                status="reviewed" if cq.reviewed_revision is not None else "unreviewed",
            ),
        )
        for cq in questions
    ]


class ReviewedCQ(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question_id: str = Field(min_length=1)
    reviewed_revision: str = Field(min_length=1, max_length=120)
    ask: bool | None = None
    rows: list[dict[str, RdfTerm]] | None = None

    @model_validator(mode="after")
    def outcome(self) -> ReviewedCQ:
        if (self.ask is None) == (self.rows is None):
            raise ValueError("select exactly one reviewed ASK or SELECT outcome")
        return self


def reviewed_answers(items: list[ReviewedCQ]) -> dict[str, ExpectedAnswer]:
    if len({item.question_id for item in items}) != len(items):
        raise InvalidRequest(
            "duplicate reviewed CQ decision",
            code="validation.review.question_duplicate",
        )
    return {
        item.question_id: ExpectedAnswer(
            reviewed_revision=item.reviewed_revision,
            ask=item.ask,
            rows=tuple(item.rows) if item.rows is not None else None,
        )
        for item in items
    }
