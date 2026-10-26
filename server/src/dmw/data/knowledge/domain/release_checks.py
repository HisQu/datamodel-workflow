"""The checks of a release (D4, accepted by Johannes 2026-10-26): every member against one
model version, and the merged release for consistency. Module B's checkers run them; these
are the values module D stores with the version and shows.

A release that does not pass is refused, so a stored report always passes. A version made
before the checks has none, and cannot be exported (knowledge-data.md, As built D4).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Final, Self

from pydantic import Field, StringConstraints

from dmw.data.knowledge.domain.result_keys import ResultKeyText
from dmw.data.knowledge.domain.values import KnowledgeModel
from dmw.kernel.checks import CheckReport, CheckStatus, overall_status
from dmw.kernel.reference_texts import CollectionVersionRefText

MAXIMUM_REASON: Final = 2000
MAXIMUM_PROBLEMS_PER_MEMBER: Final = 10
MAXIMUM_MEMBERS_WITH_PROBLEMS: Final = 100


class MemberCheckStatus(StrEnum):
    PASSED = "pass"
    FAILED = "fail"
    CANNOT_RUN = "cannot_run"
    NO_INSTANCE_DATA = "no_instance_data"
    """An annotation result: it classifies spans with a label list and states nothing of
    the model a shape or rule could check."""

    @property
    def check_status(self) -> CheckStatus:
        """What it adds to the release's status; a result without instance data passes."""
        match self:
            case MemberCheckStatus.FAILED:
                return CheckStatus.FAILED
            case MemberCheckStatus.CANNOT_RUN:
                return CheckStatus.CANNOT_RUN
            case _:
                return CheckStatus.PASSED


class MemberProblem(KnowledgeModel):
    """What the checker refused: a term the model lacks, a shapes violation, a check that
    could not run. `statement` counts from 0; `None` is about the whole member."""

    statement: Annotated[int, Field(ge=0)] | None
    reason: Annotated[str, StringConstraints(min_length=1, max_length=MAXIMUM_REASON)]

    @classmethod
    def of(cls, statement: int | None, reason: str) -> Self:
        """The checker's reason, shortened to the stored limit if it quotes a long value."""
        if len(reason) > MAXIMUM_REASON:
            reason = reason[: MAXIMUM_REASON - 1] + "…"
        return cls(statement=statement, reason=reason)


@dataclass(frozen=True, slots=True)
class InstanceDataCheck:
    """Module B's answer for one member: its problems, and the shapes report if the terms
    passed and the shapes ran."""

    problems: tuple[MemberProblem, ...]
    shapes: CheckReport | None

    @property
    def status(self) -> MemberCheckStatus:
        if self.shapes is None:  # the terms were refused, so the shapes did not run
            return MemberCheckStatus.FAILED
        match self.shapes.status:
            case CheckStatus.FAILED:
                return MemberCheckStatus.FAILED
            case CheckStatus.CANNOT_RUN:
                return MemberCheckStatus.CANNOT_RUN
            case CheckStatus.PASSED:
                return MemberCheckStatus.FAILED if self.problems else MemberCheckStatus.PASSED


class MemberCheck(KnowledgeModel):
    extraction: ResultKeyText
    written_against: CollectionVersionRefText | None
    """The model version the member was made against, which may be older than the
    release's: the instance data's model, or an annotation's turn content version."""
    status: MemberCheckStatus
    problems: tuple[MemberProblem, ...]
    """Why it did not pass: at most `MAXIMUM_PROBLEMS_PER_MEMBER`, and only for the first
    `MAXIMUM_MEMBERS_WITH_PROBLEMS` members that did not pass, so a refusal stays readable
    however many members fail. Empty for a member that passed."""


class ReleaseChecks(KnowledgeModel):
    """The check report of a release: what ran, on which model version, and what it found.
    Compact, since a release may have thousands of members: per member only its status and
    reasons; the checks that ran are named once."""

    content_version: CollectionVersionRefText
    """The one model version every member was checked against: the project's newest at
    release time. Its ontology modules are the release's model graphs."""
    status: CheckStatus
    """Of the members and the merged checks, as computed when the release was checked."""
    shapes_checks: tuple[str, ...]
    """The shapes items that ran on each member's instance data (the version's and its
    pinned libraries'), by version reference; empty if none ran."""
    members: tuple[MemberCheck, ...]
    """In member order."""
    consistency: CheckReport
    """The consistency and unsatisfiable-classes checks on the model version plus every
    member's instance data, merged, with the members' stable IRIs."""

    @classmethod
    def of(
        cls,
        content_version: str,
        shapes_checks: tuple[str, ...],
        members: tuple[MemberCheck, ...],
        consistency: CheckReport,
    ) -> Self:
        return cls(
            content_version=content_version,
            status=overall_status(
                (*(member.status.check_status for member in members), consistency.status)
            ),
            shapes_checks=shapes_checks,
            members=members,
            consistency=consistency,
        )
