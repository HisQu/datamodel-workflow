"""Response bodies of a model version's readiness for its examples (ADR-0045)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.content.public.services import ReadinessCaseKind
from dmw.kernel.checks import CheckStatus

if TYPE_CHECKING:
    from dmw.content.public.services import DataModelReadiness, ReadinessCase


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ReadinessCaseBody(_Body):
    kind: ReadinessCaseKind = Field(
        description="positive_example (must conform and be admitted as instance data), "
        "evidence_rehearsal (a known statement of it through evidence admission), "
        "negative_example (must report its expected violations), question (asked over an "
        "example), or shape_terms (a shapes item names only the data model's terms)."
    )
    check_id: str = Field(description="The example's, question's or shapes item's VersionRef.")
    title: str | None
    status: CheckStatus = Field(description="not_checked: not exercised.")
    summary: str
    witness: bool = Field(
        description="A positive example admitted, its rehearsal, or a question that "
        "recovered its declared rows over one; readiness needs one of each."
    )
    findings: list[str] = Field(
        description="Its first problems in the checks' own words; IRIs in angle brackets."
    )
    finding_count: int = Field(description="All its problems, listed or not.")

    @classmethod
    def of(cls, case: ReadinessCase) -> Self:
        return cls(
            kind=case.kind,
            check_id=case.check_id,
            title=case.title,
            status=case.status,
            summary=case.summary,
            witness=case.witness,
            findings=list(case.findings),
            finding_count=case.finding_count,
        )


class DataModelReadinessBody(_Body):
    """Whether the version is ready for the task its reviewed examples state (ADR-0045):
    computed from its checks, never stored, and no merge rule."""

    status: CheckStatus = Field(
        description="pass: ready for these cases; fail or cannot_run: a case failed or could "
        "not run; not_checked: not exercised (no positive example admitted, no question "
        "recovering its rows over one, no evidence rehearsal, or a case not checked)."
    )
    summary: str
    cases: list[ReadinessCaseBody]

    @classmethod
    def of(cls, readiness: DataModelReadiness) -> Self:
        return cls(
            status=readiness.status,
            summary=readiness.summary,
            cases=[ReadinessCaseBody.of(case) for case in readiness.cases],
        )
