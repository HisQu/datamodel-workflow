"""One byte budget for a release's check report (D4): what it lists of the checkers' texts.

A report is stored with its version in one MongoDB document and sent whole in a refusal, but
the checkers quote data: a shapes message or a contradiction may name a literal of any
length. So a report keeps everything that says what ran and how it ended (statuses, counts,
rule sets, summaries) and lists the checkers' texts only within a budget:

- a text longer than `MAXIMUM_TEXT` is cut and ends in `[shortened from N characters]`;
- an involved triple longer than `MAXIMUM_TEXT` is left out, and its finding's message
  says so (`[N involved triples left out: …]`);
- once the listed texts reach `MAXIMUM_LISTED_BYTES`, further findings and reasons are not
  listed: a finding's absence shows in `finding_count`, a reason's in its member's status.

The consistency findings are listed first, because they are about the whole release; then
the members' reasons in member order. Pure functions.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.domain.release_checks import MemberCheck, MemberProblem
    from dmw.kernel.checks import CheckFinding, CheckReport, CheckResult

MAXIMUM_TEXT: Final = 2000
"""Characters of one listed text: a message, a reason, a focus term, an involved triple."""
MAXIMUM_LISTED_BYTES: Final = 256 * 1024
"""UTF-8 bytes of all listed texts of one report together."""


@dataclass(slots=True)
class _Budget:
    remaining: int = MAXIMUM_LISTED_BYTES
    shortened: bool = False
    full: bool = False

    def take(self, texts: Sequence[str]) -> bool:
        """Whether these texts still fit; once one item does not, nothing more is listed,
        so the listing is always a prefix."""
        cost = sum(len(text.encode()) for text in texts)
        if self.full or cost > self.remaining:
            self.full = self.shortened = True
            return False
        self.remaining -= cost
        return True


def bounded(
    members: Sequence[MemberCheck], consistency: CheckReport
) -> tuple[tuple[MemberCheck, ...], CheckReport, bool]:
    """The members and the consistency report as a report lists them, and whether anything
    was shortened or left out."""
    budget = _Budget()
    results = tuple(_result(result, budget) for result in consistency.results)
    listed = tuple(_member(member, budget) for member in members)
    return listed, replace(consistency, results=results), budget.shortened


def shortened_text(text: str, limit: int = MAXIMUM_TEXT) -> tuple[str, bool]:
    """`text`, or its start ending in an explicit marker, within `limit` characters."""
    if len(text) <= limit:
        return text, False
    marker = f"… [shortened from {len(text):,} characters]"
    return text[: limit - len(marker)] + marker, True


def _result(result: CheckResult, budget: _Budget) -> CheckResult:
    summary = _text(result.summary, budget)
    findings: list[CheckFinding] = []
    for finding in result.findings:
        bounded_finding = _finding(finding, budget)
        texts = [
            bounded_finding.message,
            bounded_finding.focus or "",
            *(triple.n_triples for triple in bounded_finding.involved_triples),
        ]
        if budget.take(texts):
            findings.append(bounded_finding)
    return replace(result, summary=summary, findings=tuple(findings))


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
        reason = _text(problem.reason, budget)
        if not budget.take([reason]):
            break
        problems.append(problem.model_copy(update={"reason": reason}))
    if len(problems) == len(member.problems) and all(
        new.reason == old.reason for new, old in zip(problems, member.problems, strict=True)
    ):
        return member
    return member.model_copy(update={"problems": tuple(problems)})


def _text(text: str, budget: _Budget, limit: int = MAXIMUM_TEXT) -> str:
    result, shortened = shortened_text(text, limit)
    budget.shortened = budget.shortened or shortened
    return result
