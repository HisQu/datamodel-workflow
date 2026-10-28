"""The checks of a release (D4, accepted by Johannes 2026-10-26): every member's terms
against one model version, then the shapes and the consistency checks on the merged release
as it is published. Module B's checkers run them; these are the values module D stores with
the version and shows.

A release that does not pass is refused, so a stored report always passes. A version made
before the checks has none, and cannot be exported (knowledge-data.md, As built D4).
"""

from __future__ import annotations

from dataclasses import replace
from enum import StrEnum
from typing import Annotated, Final

from pydantic import Field, StringConstraints

from dmw.data.knowledge.domain.release_report_budget import (
    Listed,
    ReportLimits,
    bounded,
    without_texts,
)
from dmw.data.knowledge.domain.result_keys import ResultKeyText
from dmw.data.knowledge.domain.values import KnowledgeModel
from dmw.kernel.checks import (
    CannotRunReason,
    CheckKind,
    CheckReport,
    CheckResult,
    CheckStatus,
    RuleSet,
    overall_status,
)
from dmw.kernel.reference_texts import CollectionVersionRefText

REPORT_CHECK_ID: Final = "release_report"
"""The ID of the one result of a release whose report cannot fit."""
REPORT_ENGINE: Final = "dmw-release-report/1"
"""The `engine` of that compact report: DMW's report bounds, not a check engine."""
_FITTING_ROUNDS: Final = 4
"""Text counts JSON while the store counts BSON; each round takes back the difference."""
_LONGEST_CHECK_ID: Final = 120
"""Longer than a version reference (`<item>@<blob>`, 77 characters), the longest check ID."""
_LONGEST_ENGINE: Final = 300
_LARGEST_COUNT: Final = 2**62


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
        limits: ReportLimits,
    ) -> ReleaseChecks:
        """The report of these results within `limits` (`release_report_budget`): the
        skeleton counted first, then the texts fitted into what is left, then the whole
        measured as its record store keeps it. A skeleton that cannot fit gives `too_large`
        instead."""
        member_statuses = (member.status.check_status for member in members)
        status = overall_status(
            (
                *(status for status in member_statuses if status is not None),
                shapes.status,
                consistency.status,
            )
        )

        def assembled(listed: Listed) -> ReleaseChecks:
            return cls(
                content_version=content_version,
                status=status,
                members=listed.members,
                shapes=listed.reports[0],
                consistency=listed.reports[1],
                attribution_complete=attribution_complete(shapes),
                shortened=listed.shortened,
            )

        checks = len(shapes.results) + len(consistency.results)
        skeleton = _report_size(assembled(without_texts(members, (shapes, consistency))), limits)
        if skeleton > limits.maximum_report_bytes:
            return cls.too_large(
                content_version, members=len(members), checks=checks, needed=skeleton, limits=limits
            )
        text_bytes = min(limits.maximum_text_bytes, limits.maximum_report_bytes - skeleton)
        for _ in range(_FITTING_ROUNDS):
            report = assembled(bounded(members, (shapes, consistency), text_bytes))
            over = _report_size(report, limits) - limits.maximum_report_bytes
            if over <= 0:
                return report
            text_bytes -= over
        return cls.too_large(
            content_version, members=len(members), checks=checks, needed=skeleton, limits=limits
        )

    @classmethod
    def before_run(
        cls, content_version: str, members: tuple[MemberCheck, ...], limits: ReportLimits
    ) -> ReleaseChecks | None:
        """`None` if a report of these member entries (at their largest) and of the most
        checks one run may hold can fit; else the refusal, before any check runs."""
        placeholder = CheckResult(
            check_id="x" * _LONGEST_CHECK_ID,
            kind=CheckKind.UNSATISFIABLE_CLASSES,
            status=CheckStatus.CANNOT_RUN,
            summary="",
            cannot_run_reason=CannotRunReason.INVALID_EXPECTED_RESULT,
            findings=(),
            finding_count=_LARGEST_COUNT,
            solution_count=_LARGEST_COUNT,
            rule_set=RuleSet(name="x" * _LONGEST_CHECK_ID, rules=("x" * 16,) * 16),
        )
        largest = CheckReport(
            engine="x" * _LONGEST_ENGINE,
            asserted_triple_count=_LARGEST_COUNT,
            inferred_triple_count=_LARGEST_COUNT,
            results=(placeholder,) * limits.maximum_checks_per_run,
        )
        empty = replace(largest, results=())
        skeleton = cls(
            content_version=content_version,
            status=CheckStatus.CANNOT_RUN,
            members=members,
            shapes=largest,
            consistency=empty,
            attribution_complete=False,
            shortened=False,
        )
        needed = _report_size(skeleton, limits)
        if needed <= limits.maximum_report_bytes:
            return None
        return cls.too_large(
            content_version, members=len(members), checks=None, needed=needed, limits=limits
        )

    @classmethod
    def too_large(
        cls,
        content_version: str,
        *,
        members: int,
        checks: int | None,
        needed: int,
        limits: ReportLimits,
    ) -> ReleaseChecks:
        """The compact refusal of a release whose report cannot fit even without texts: one
        `cannot_run` result with what was asked for and what is left out. Never a pass."""
        asked = f"{members:,} members" + (f" and {checks:,} checks" if checks is not None else "")
        ran = (
            "No check ran"
            if checks is None
            else f"The checks ran, but no result is kept: {checks:,} checks omitted"
        )
        summary = (
            f"A report of {asked} needs {needed:,} bytes before any text, more than the "
            f"{limits.maximum_report_bytes:,} it may take (data.knowledge."
            f"maximum_check_report_bytes). {ran}; {members:,} member entries omitted."
        )
        refusal = CheckResult(
            check_id=REPORT_CHECK_ID,
            kind=CheckKind.RUN,
            status=CheckStatus.CANNOT_RUN,
            summary=summary,
            cannot_run_reason=CannotRunReason.REPORT_TOO_LARGE,
            findings=(),
            finding_count=0,
            solution_count=None,
        )
        empty = CheckReport(REPORT_ENGINE, 0, None, ())
        return cls(
            content_version=content_version,
            status=CheckStatus.CANNOT_RUN,
            members=(),
            shapes=replace(empty, results=(refusal,)),
            consistency=empty,
            attribution_complete=True,
            shortened=True,
        )


def _report_size(report: ReleaseChecks, limits: ReportLimits) -> int:
    return limits.report_size(report.model_dump(mode="json"))


def attribution_complete(shapes: CheckReport) -> bool:
    """Whether the engine listed every finding of every failed shapes check."""
    return not any(
        result.status is CheckStatus.FAILED and len(result.findings) < result.finding_count
        for result in shapes.results
    )
