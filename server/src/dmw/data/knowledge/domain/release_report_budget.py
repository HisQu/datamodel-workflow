"""One byte budget for a release's check report (D4): what it lists of the checkers' texts.

A report is stored with its version in one MongoDB document and sent whole in a refusal, but
the checkers quote data: a shapes message or a contradiction may name a literal of any
length. So a report keeps everything that says what ran and how it ended (statuses, counts,
rule sets) and lists the checkers' texts within a budget of the JSON they take, encoded as
the report is stored and sent (a control character such as U+0001 costs six bytes):

- every check's summary is kept, cut like any text longer than `MAXIMUM_TEXT`;
- a text longer than `MAXIMUM_TEXT` characters is cut and ends in `[shortened from N
  characters]`;
- an involved triple longer than `MAXIMUM_TEXT` is left out, and its finding's message
  says so (`[N involved triples left out: …]`);
- the summaries count first; the listed findings (shapes, then consistency) and then the
  members' reasons, in member order, fill what is left of `MAXIMUM_LISTED_BYTES`; once the
  next one does not fit, no further finding or reason is listed. A finding's absence shows
  in `finding_count`, a reason's in its member's status. Only the summaries, one per check
  and each cut to `MAXIMUM_TEXT`, can take the listing past the budget.

Pure functions.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from pydantic_core import to_json

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.domain.release_checks import MemberCheck, MemberProblem
    from dmw.kernel.checks import CheckFinding, CheckReport, CheckResult

MAXIMUM_TEXT: Final = 2000
"""Characters of one listed text: a summary, a message, a reason, a focus term, an
involved triple."""
MAXIMUM_LISTED_BYTES: Final = 256 * 1024
"""Bytes of JSON that all listed summaries, findings and reasons of one report take."""


@dataclass(frozen=True, slots=True)
class Listed:
    members: tuple[MemberCheck, ...]
    reports: tuple[CheckReport, ...]
    """In the order given."""
    shortened: bool


@dataclass(slots=True)
class _Budget:
    remaining: int = MAXIMUM_LISTED_BYTES
    shortened: bool = False
    full: bool = False

    def spend(self, encoded: int) -> None:
        """For what is always listed: the summaries."""
        self.remaining -= encoded

    def take(self, encoded: int) -> bool:
        """Whether an item of this many bytes still fits; once one does not, nothing more is
        listed, so a listing is always a prefix."""
        if self.full or encoded > self.remaining:
            self.full = self.shortened = True
            return False
        self.remaining -= encoded
        return True


def bounded(members: Sequence[MemberCheck], reports: Sequence[CheckReport]) -> Listed:
    """The members and the reports as a report lists them."""
    budget = _Budget()
    summarised = tuple(
        replace(report, results=tuple(_summarised(result, budget) for result in report.results))
        for report in reports
    )
    listed_reports = tuple(
        replace(report, results=tuple(_listed(result, budget) for result in report.results))
        for report in summarised
    )
    listed_members = tuple(_member(member, budget) for member in members)
    return Listed(listed_members, listed_reports, budget.shortened)


def shortened_text(text: str, limit: int = MAXIMUM_TEXT) -> tuple[str, bool]:
    """`text`, or its start ending in an explicit marker, within `limit` characters."""
    if len(text) <= limit:
        return text, False
    marker = f"… [shortened from {len(text):,} characters]"
    return text[: limit - len(marker)] + marker, True


def encoded_size(value: object) -> int:
    """Bytes `value` takes in the stored and sent JSON, with its separating comma."""
    return len(to_json(value)) + 1


def _summarised(result: CheckResult, budget: _Budget) -> CheckResult:
    summary = _text(result.summary, budget)
    budget.spend(encoded_size(summary))
    return replace(result, summary=summary)


def _listed(result: CheckResult, budget: _Budget) -> CheckResult:
    findings: list[CheckFinding] = []
    for finding in result.findings:
        bounded_finding = _finding(finding, budget)
        if budget.take(encoded_size(bounded_finding)):
            findings.append(bounded_finding)
    return replace(result, findings=tuple(findings))


def _finding(finding: CheckFinding, budget: _Budget) -> CheckFinding:
    kept = tuple(t for t in finding.involved_triples if len(t.n_triples) <= MAXIMUM_TEXT)
    left_out = len(finding.involved_triples) - len(kept)
    note = ""
    if left_out:
        budget.shortened = True
        noun = "triple" if left_out == 1 else "triples"
        note = f" [{left_out} involved {noun} left out: longer than {MAXIMUM_TEXT:,} characters]"
    return replace(
        finding,
        message=_text(finding.message, budget, MAXIMUM_TEXT - len(note)) + note,
        focus=_text(finding.focus, budget) if finding.focus is not None else None,
        involved_triples=kept,
    )


def _member(member: MemberCheck, budget: _Budget) -> MemberCheck:
    problems: list[MemberProblem] = []
    for problem in member.problems:
        listed = problem.model_copy(update={"reason": _text(problem.reason, budget)})
        if not budget.take(encoded_size(listed)):
            break
        problems.append(listed)
    if problems == list(member.problems):
        return member
    return member.model_copy(update={"problems": tuple(problems)})


def _text(text: str, budget: _Budget, limit: int = MAXIMUM_TEXT) -> str:
    result, shortened = shortened_text(text, limit)
    budget.shortened = budget.shortened or shortened
    return result
