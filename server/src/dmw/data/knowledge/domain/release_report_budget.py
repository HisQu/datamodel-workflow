"""The bounds of a release's check report (D4): what it lists of the checkers' texts.

A report is stored with its version in one MongoDB document and sent whole in a refusal, but
the checkers quote data, and a model may hold many checks. Three settings bound it
(`ReportLimits`): the checks one run may hold (`data.checks.maximum_checks_per_run`), the
texts together (`data.knowledge.maximum_check_report_text_bytes`) and the whole report
(`data.knowledge.maximum_check_report_bytes`, by `report_size`). `ReleaseChecks.of` counts
the skeleton first (statuses, counts, IDs, rule sets and the member entries), then fits the
texts into what is left, at most the text budget:

- texts are counted as the JSON they become (a control character such as U+0001 takes six
  bytes), and every listed text, summaries included, fits the text budget;
- a text longer than `MAXIMUM_TEXT` characters is cut and ends in `[shortened from N
  characters]`;
- the summaries come first, kept for every check: if together they would take more than half
  the budget, each is cut to an equal share (marked the same way);
- an involved triple longer than `MAXIMUM_TEXT` is left out, and its finding's message says
  so (`[N involved triples left out: …]`);
- then the shapes findings, the consistency findings and the members' reasons, in member
  order, fill the rest; once the next one does not fit, no further finding or reason is
  listed. A finding's absence shows in `finding_count`, a reason's in its member's status.

Pure functions. The report's size is a rule of its own, not whatever a store makes of it, so a
report is cut at the same place whichever store keeps it.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, cast

from pydantic_core import to_json

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from dmw.data.knowledge.domain.release_checks import MemberCheck, MemberProblem
    from dmw.kernel.checks import CheckFinding, CheckReport, CheckResult

MAXIMUM_TEXT: Final = 2000
"""Characters of one listed text: a summary, a message, a reason, a focus term, an
involved triple."""
_LEFT_OUT: Final = "…"
_INT32_MINIMUM: Final = -(2**31)
_INT32_MAXIMUM: Final = 2**31 - 1
"""A summary that not even its marker fits: one character, never an empty text."""


@dataclass(frozen=True, slots=True)
class ReportLimits:
    """The settings that bound a release's check report."""

    maximum_text_bytes: int
    """`data.knowledge.maximum_check_report_text_bytes`."""
    maximum_report_bytes: int
    """`data.knowledge.maximum_check_report_bytes`, as `report_size` counts."""
    maximum_checks_per_run: int
    """`data.checks.maximum_checks_per_run`: the most results a report must make room for."""


@dataclass(frozen=True, slots=True)
class Listed:
    members: tuple[MemberCheck, ...]
    reports: tuple[CheckReport, ...]
    """In the order given."""
    shortened: bool


@dataclass(slots=True)
class _Budget:
    remaining: int
    shortened: bool = False
    full: bool = False

    def spend(self, encoded: int) -> None:
        """For what is always listed: the summaries, already cut to their share."""
        self.remaining -= encoded

    def take(self, encoded: int) -> bool:
        """Whether an item of this many bytes still fits; once one does not, nothing more is
        listed, so a listing is always a prefix."""
        if self.full or encoded > self.remaining:
            self.full = self.shortened = True
            return False
        self.remaining -= encoded
        return True


def bounded(
    members: Sequence[MemberCheck], reports: Sequence[CheckReport], text_bytes: int
) -> Listed:
    """The members and the reports as a report lists them within `text_bytes` of texts."""
    budget = _Budget(remaining=text_bytes)
    results = [result for report in reports for result in report.results]
    summaries = [shortened_text(result.summary)[0] for result in results]
    share = (
        None
        if sum(encoded_size(summary) for summary in summaries) <= text_bytes // 2
        else (text_bytes // 2) // max(len(results), 1)
    )
    summarised = tuple(
        replace(report, results=tuple(_summarised(r, budget, share) for r in report.results))
        for report in reports
    )
    listed_reports = tuple(
        replace(report, results=tuple(_listed(result, budget) for result in report.results))
        for report in summarised
    )
    listed_members = tuple(_member(member, budget) for member in members)
    return Listed(listed_members, listed_reports, budget.shortened)


def without_texts(members: Sequence[MemberCheck], reports: Sequence[CheckReport]) -> Listed:
    """The skeleton: every status, count, ID and rule set, and no text at all."""
    return Listed(
        tuple(member.model_copy(update={"problems": ()}) for member in members),
        tuple(
            replace(
                report,
                results=tuple(replace(r, summary="", findings=()) for r in report.results),
            )
            for report in reports
        ),
        shortened=False,
    )


def shortened_text(text: str, limit: int = MAXIMUM_TEXT) -> tuple[str, bool]:
    """`text`, or its start ending in an explicit marker, within `limit` characters."""
    if len(text) <= limit:
        return text, False
    marker = f"… [shortened from {len(text):,} characters]"
    return text[: max(limit - len(marker), 0)] + marker, True


def encoded_size(value: object) -> int:
    """Bytes `value` takes in the stored and sent JSON, with its separating comma."""
    return len(to_json(value)) + 1


def report_size(report: Mapping[str, object]) -> int:
    """Bytes of `report`, a JSON object, counted by BSON's length rules (bsonspec.org): the
    measure the bound has always used, kept so that changing the store cuts no report
    differently."""
    return _object_size(report.items())


def _object_size(members: Iterable[tuple[str, object]]) -> int:
    """Its length, then each member's type byte, NUL-terminated name and value, then a NUL."""
    return 4 + sum(len(name.encode()) + 2 + _value_size(value) for name, value in members) + 1


def _value_size(value: object) -> int:  # noqa: PLR0911 - one return per JSON type
    match value:
        case None:
            return 0
        case bool():
            return 1
        case int() if _INT32_MINIMUM <= value <= _INT32_MAXIMUM:
            return 4
        case int() | float():
            return 8
        case str():
            return 4 + len(value.encode()) + 1
        case Mapping():
            return _object_size(cast("Mapping[str, object]", value).items())
        case list() | tuple():
            return _object_size((str(index), item) for index, item in enumerate(value))
        case _:
            message = f"A report holds only JSON values, not {type(value).__name__}."
            raise TypeError(message)


def _fitted(text: str, maximum_bytes: int) -> tuple[str, bool]:
    """`text`, or its longest marked start, within `maximum_bytes` of JSON."""
    if encoded_size(text) <= maximum_bytes:
        return text, False
    low, high = 0, len(text)
    while low < high:
        middle = (low + high + 1) // 2
        candidate = text[:middle] + f"… [shortened from {len(text):,} characters]"
        if encoded_size(candidate) <= maximum_bytes:
            low = middle
        else:
            high = middle - 1
    fitted = text[:low] + f"… [shortened from {len(text):,} characters]"
    return (fitted if encoded_size(fitted) <= maximum_bytes else _LEFT_OUT), True


def _summarised(result: CheckResult, budget: _Budget, share: int | None) -> CheckResult:
    summary = _text(result.summary, budget)
    if share is not None:
        summary, cut = _fitted(summary, share)
        budget.shortened = budget.shortened or cut
    budget.spend(encoded_size(summary))
    return replace(result, summary=summary)


def _listed(result: CheckResult, budget: _Budget) -> CheckResult:
    findings: list[CheckFinding] = []
    for finding in result.findings:
        bounded_finding = _finding(finding, budget)
        if budget.take(encoded_size(bounded_finding)):
            findings.append(bounded_finding)
    if len(findings) < len(result.findings):
        budget.shortened = True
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
    budget.shortened = True
    return member.model_copy(update={"problems": tuple(problems)})


def _text(text: str, budget: _Budget, limit: int = MAXIMUM_TEXT) -> str:
    result, shortened = shortened_text(text, limit)
    budget.shortened = budget.shortened or shortened
    return result
