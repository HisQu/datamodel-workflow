"""The checks of a release (D4, accepted by Johannes 2026-10-26): every member's terms
against one model version, then the shapes and the consistency checks on the merged release
as it is published. Module B's checkers run them; these are the values module D stores with
the version and shows.

A release that does not pass is refused, so a stored report always passes. A version made
before the checks has none, and cannot be exported (knowledge-data.md, As built D4).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Self

from pydantic import Field, StringConstraints

from dmw.data.knowledge.domain.release_report_budget import bounded
from dmw.data.knowledge.domain.result_keys import ResultKeyText
from dmw.data.knowledge.domain.values import KnowledgeModel
from dmw.kernel.checks import CheckReport, CheckStatus, overall_status
from dmw.kernel.reference_texts import CollectionVersionRefText


class MemberCheckStatus(StrEnum):
    """A member's overall outcome: its terms and its shapes outcome together."""

    PASSED = "pass"
    FAILED = "fail"
    CANNOT_RUN = "cannot_run"
    NOT_DETERMINED = "not_determined"
    """Its terms pass, but the merged shapes failed and the engine did not list every
    finding, and no listed one involves this member: whether one of the unlisted findings
    does cannot be told. Neither a pass nor a failure."""
    NO_INSTANCE_DATA = "no_instance_data"
    """An annotation result: it classifies spans with a label list and states nothing of
    the model a shape or rule could check."""

    @property
    def check_status(self) -> CheckStatus | None:
        """What it adds to the release's status, if anything. A member whose outcome is not
        determined adds nothing: the merged shapes report it comes from has failed."""
        match self:
            case MemberCheckStatus.FAILED:
                return CheckStatus.FAILED
            case MemberCheckStatus.CANNOT_RUN:
                return CheckStatus.CANNOT_RUN
            case MemberCheckStatus.PASSED:
                return CheckStatus.PASSED
            case _:
                return None


class TermsOutcome(StrEnum):
    """Whether a member's statements use only the model's terms (the K-9 gate)."""

    PASSED = "pass"
    FAILED = "fail"


class ShapesOutcome(StrEnum):
    """What the merged shapes say about one member."""

    PASSED = "pass"
    """Established: every finding of every failed shapes check is listed, none involves it."""
    FAILED = "fail"
    """A listed violation involves it."""
    CANNOT_RUN = "cannot_run"
    NOT_DETERMINED = "not_determined"
    """No listed violation involves it, but some findings are not listed (the engine lists
    at most `maximum_findings_per_check` per check)."""


class MemberProblem(KnowledgeModel):
    """Why a member did not pass: a term the model lacks, or a shapes violation its
    published triples are involved in. `statement` counts from 0; `None` is about the whole
    member, or about a node it names."""

    statement: Annotated[int, Field(ge=0)] | None
    reason: Annotated[str, StringConstraints(min_length=1)]
    """As the checker gave it; a report shortens it to its budget (`release_report_budget`)."""


class MemberCheck(KnowledgeModel):
    extraction: ResultKeyText
    written_against: CollectionVersionRefText | None
    """The model version the member was made against, which may be older than the
    release's: the instance data's model, or an annotation's turn content version."""
    status: MemberCheckStatus
    terms: TermsOutcome | None
    """`None` for an annotation result."""
    shapes: ShapesOutcome | None
    """`None` for an annotation result."""
    problems: tuple[MemberProblem, ...]
    """Why it did not pass, as far as the report's byte budget lists reasons. Empty for a
    member that passed."""


class ReleaseChecks(KnowledgeModel):
    """The check report of a release: what ran, on which model version, and what it found.
    Compact, since a release may have thousands of members: per member only its status and
    reasons; the checkers' texts within one byte budget (`release_report_budget`)."""

    content_version: CollectionVersionRefText
    """The one model version every member was checked against: a snapshot, the project's
    newest when the checks started; a merge while they run does not change it. Its ontology
    modules are the release's model graphs."""
    status: CheckStatus
    """Of the members, the shapes and the consistency checks, as computed when the release
    was checked."""
    members: tuple[MemberCheck, ...]
    """In member order."""
    shapes: CheckReport
    """The version's shapes (and its pinned libraries') on the merged release as it is
    published, with the members' stable IRIs. Each violation also names the members it
    involves (`MemberCheck.problems`)."""
    consistency: CheckReport
    """The consistency and unsatisfiable-classes checks on the same merged graph, from the
    same run."""
    attribution_complete: bool
    """Whether every finding of every failed shapes check is listed, so each member's
    shapes outcome is established. If not, members no listed violation involves are
    `not_determined` (the engine's listing limit, before the byte budget)."""
    shortened: bool
    """Whether the budget shortened a text or left out a finding, an involved triple or a
    reason. Statuses, counts and rule sets are always complete."""

    @classmethod
    def of(
        cls,
        content_version: str,
        members: tuple[MemberCheck, ...],
        shapes: CheckReport,
        consistency: CheckReport,
    ) -> Self:
        """The report of these results, its texts within the budget."""
        listed = bounded(members, (shapes, consistency))
        member_statuses = (member.status.check_status for member in members)
        return cls(
            content_version=content_version,
            status=overall_status(
                (
                    *(status for status in member_statuses if status is not None),
                    shapes.status,
                    consistency.status,
                )
            ),
            members=listed.members,
            shapes=listed.reports[0],
            consistency=listed.reports[1],
            attribution_complete=attribution_complete(shapes),
            shortened=listed.shortened,
        )


def attribution_complete(shapes: CheckReport) -> bool:
    """Whether the engine listed every finding of every failed shapes check."""
    return not any(
        result.status is CheckStatus.FAILED and len(result.findings) < result.finding_count
        for result in shapes.results
    )
