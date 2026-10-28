"""A release's check report keeps to its bounds (D4; Sol review, rounds 2 and 3): it is stored
with its version and sent whole in a refusal. The skeleton counts first; every text, summaries
included, fits the text budget counted as JSON; the whole fits its limit as the record store
that keeps it counts it. Statuses, counts and rule sets stay complete; shortened and left-out
texts are marked; a skeleton that cannot fit is refused compactly."""

from __future__ import annotations

from dataclasses import replace
from typing import Final

import bson
import pytest

from dmw.data import (
    MemberCheck,
    MemberCheckStatus,
    MemberProblem,
    ReleaseChecks,
    ShapesOutcome,
    TermsOutcome,
)
from dmw.data.knowledge.domain.release_report_budget import MAXIMUM_TEXT
from dmw.kernel.checks import (
    CannotRunReason,
    CheckFinding,
    CheckKind,
    CheckReport,
    CheckResult,
    CheckStatus,
    FindingSeverity,
    InvolvedTriple,
    RuleSet,
)
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.report_limits import shipped_limits

LONG: Final = "x" * 100_000
EX: Final = "http://example.invalid/fictional#"
MEMBER: Final = f"{fictional.THREAD}#7"
LIMITS: Final = shipped_limits()
NO_SHAPES: Final = CheckReport(
    engine="fictional engine", asserted_triple_count=3, inferred_triple_count=5, results=()
)


def _consistency(*findings: CheckFinding, summary: str = "") -> CheckReport:
    return replace(
        NO_SHAPES,
        results=(
            CheckResult(
                check_id="consistency",
                kind=CheckKind.CONSISTENCY,
                status=CheckStatus.FAILED,
                summary=summary or f"{len(findings)} contradictions found.",
                cannot_run_reason=None,
                findings=findings,
                finding_count=len(findings),
                solution_count=None,
                rule_set=RuleSet(name="OWL 2 RL subset", rules=("cax-dw", "eq-diff1")),
            ),
        ),
    )


def _passing_shapes(count: int, summary: str) -> CheckReport:
    return replace(
        NO_SHAPES,
        results=tuple(
            CheckResult(
                check_id=f"01a00000-0000-7000-8000-{index:012d}@{'c' * 40}",
                kind=CheckKind.SHAPES,
                status=CheckStatus.PASSED,
                summary=summary,
                cannot_run_reason=None,
                findings=(),
                finding_count=0,
                solution_count=None,
            )
            for index in range(count)
        ),
    )


def _finding(literal: str) -> CheckFinding:
    triple = f'<{EX}ada> <{EX}name> "{literal}" .'
    return CheckFinding(
        message=f'<{EX}ada> is "{literal}" and not.',
        severity=FindingSeverity.VIOLATION,
        focus=f"<{EX}ada>",
        rule="cax-dw",
        involved_triples=(
            InvolvedTriple(n_triples=triple, asserted=True),
            InvolvedTriple(n_triples=f"<{EX}ada> a <{EX}Person> .", asserted=True),
        ),
    )


def _members(count: int, reason: str | None) -> tuple[MemberCheck, ...]:
    return tuple(
        MemberCheck(
            extraction=f"{fictional.THREAD}#{entry}",
            written_against=fictional.CONTENT_VERSION,
            status=MemberCheckStatus.FAILED if reason else MemberCheckStatus.PASSED,
            terms=TermsOutcome.FAILED if reason else TermsOutcome.PASSED,
            shapes=ShapesOutcome.PASSED,
            problems=(MemberProblem(statement=0, reason=reason),) if reason else (),
        )
        for entry in range(1, count + 1)
    )


def _report(
    consistency: CheckReport, *members: MemberCheck, shapes: CheckReport = NO_SHAPES
) -> ReleaseChecks:
    return ReleaseChecks.of(fictional.CONTENT_VERSION, members, shapes, consistency, LIMITS)


def _listed_bytes(checks: ReleaseChecks) -> int:
    """What the listed texts add to the stored JSON: the report against the same report with
    every finding, reason and summary emptied."""

    def bare(report: CheckReport) -> CheckReport:
        return replace(
            report, results=tuple(replace(r, findings=(), summary="") for r in report.results)
        )

    skeleton = checks.model_copy(
        update={
            "members": tuple(m.model_copy(update={"problems": ()}) for m in checks.members),
            "shapes": bare(checks.shapes),
            "consistency": bare(checks.consistency),
        }
    )
    return len(checks.model_dump_json().encode()) - len(skeleton.model_dump_json().encode())


def _stored(checks: ReleaseChecks) -> int:
    return len(bson.encode(checks.model_dump(mode="json")))


def test_the_record_store_that_keeps_a_report_measures_it() -> None:
    """D decides what a report lists; the store that keeps it measures it (BA10-03), so a
    store that needs more bytes for the same report gets a shorter listing."""
    consistency = _consistency(*(_finding("x" * 1500) for _ in range(40)))
    full = _report(consistency)
    limits = replace(LIMITS, maximum_report_bytes=_stored(full))

    def with_overhead(report: dict[str, object]) -> int:
        return LIMITS.report_size(report) + 20_000

    as_stored = ReleaseChecks.of(fictional.CONTENT_VERSION, (), NO_SHAPES, consistency, limits)
    larger = ReleaseChecks.of(
        fictional.CONTENT_VERSION,
        (),
        NO_SHAPES,
        consistency,
        replace(limits, report_size=with_overhead),
    )

    assert as_stored == full
    assert not as_stored.shortened
    assert larger.shortened
    assert len(larger.consistency.results[0].findings) < len(full.consistency.results[0].findings)
    assert with_overhead(larger.model_dump(mode="json")) <= limits.maximum_report_bytes


def test_one_finding_quoting_a_huge_literal_is_shortened_and_its_evidence_marked() -> None:
    """Round 1's case: one contradiction naming a 100,000-character literal made a 302 KB
    refusal."""
    checks = _report(_consistency(_finding(LONG)))

    (result,) = checks.consistency.results
    (finding,) = result.findings
    assert len(checks.model_dump_json()) < 10_000
    assert checks.shortened
    assert len(finding.message) <= MAXIMUM_TEXT
    assert "[shortened from 100," in finding.message
    assert "[1 involved triple left out: longer than 2,000 characters]" in finding.message
    assert [t.n_triples for t in finding.involved_triples] == [f"<{EX}ada> a <{EX}Person> ."]
    assert (result.status, result.finding_count, result.rule_set) == (
        CheckStatus.FAILED,
        1,
        RuleSet(name="OWL 2 RL subset", rules=("cax-dw", "eq-diff1")),
    )
    assert checks.status is CheckStatus.FAILED


@pytest.mark.parametrize("unit", ["x", "\x01", "ä"])
def test_every_text_summaries_included_fits_the_budget_as_stored_json(unit: str) -> None:
    """Round 2's case: counted as characters, 262,000 bytes of U+0001 became 1.65 MB."""
    checks = _report(
        _consistency(*(_finding(unit * 1500) for _ in range(100)), summary=unit * 3000),
        *_members(399, unit * 3000),
    )

    assert checks.shortened
    assert _listed_bytes(checks) <= LIMITS.maximum_text_bytes
    (result,) = checks.consistency.results
    assert result.finding_count == 100
    assert [member.status for member in checks.members] == [MemberCheckStatus.FAILED] * 399
    assert checks.members[-1].problems == (), "its reason no longer fits the budget"


@pytest.mark.parametrize("unit", ["s", "\x01"])
def test_a_thousand_long_summaries_are_cut_to_fit_and_marked(unit: str) -> None:
    """Round 3's case: summaries sat outside the budget; 2,000 summaries of 2,000 U+0001
    made 24 MB. Now the most checks a run may hold, each with a 2,000-character summary."""
    checks = _report(
        _consistency(), shapes=_passing_shapes(LIMITS.maximum_checks_per_run, unit * 2000)
    )

    assert checks.status is CheckStatus.FAILED  # the fictional consistency result failed
    assert checks.shortened
    assert _listed_bytes(checks) <= LIMITS.maximum_text_bytes
    assert _stored(checks) <= LIMITS.maximum_report_bytes
    assert len(checks.shapes.results) == LIMITS.maximum_checks_per_run
    assert all("[shortened from 2,000 characters]" in r.summary for r in checks.shapes.results)


def test_ten_thousand_members_and_the_most_checks_fit_the_stored_report() -> None:
    passing = replace(_consistency(), results=())
    checks = _report(
        passing,
        *_members(10_000, None),
        shapes=_passing_shapes(LIMITS.maximum_checks_per_run, "No violation of the shapes."),
    )

    assert checks.status is CheckStatus.PASSED
    assert len(checks.members) == 10_000
    assert _stored(checks) <= LIMITS.maximum_report_bytes
    assert ReleaseChecks.before_run(fictional.CONTENT_VERSION, checks.members, LIMITS) is None


def test_a_skeleton_that_cannot_fit_is_refused_in_one_compact_result() -> None:
    tight = shipped_limits(maximum_report_bytes=20_000)

    after = ReleaseChecks.of(
        fictional.CONTENT_VERSION,
        _members(200, None),
        _passing_shapes(50, "No violation."),
        replace(_consistency(), results=()),
        tight,
    )
    before = ReleaseChecks.before_run(fictional.CONTENT_VERSION, _members(200, None), tight)

    for refusal, ran in ((after, "50 checks omitted"), (before, "No check ran")):
        assert refusal is not None
        assert refusal.status is CheckStatus.CANNOT_RUN, "never a pass"
        (result,) = refusal.shapes.results
        assert (result.kind, result.cannot_run_reason) == (
            CheckKind.RUN,
            CannotRunReason.REPORT_TOO_LARGE,
        )
        assert ran in result.summary
        assert "200 member entries omitted" in result.summary
        assert refusal.members == ()
        assert _stored(refusal) < 2_000


def test_a_summary_is_kept_but_cut_like_any_long_text() -> None:
    checks = _report(_consistency(summary="s" * 3000))

    (result,) = checks.consistency.results
    assert len(result.summary) == MAXIMUM_TEXT
    assert result.summary.endswith("[shortened from 3,000 characters]")
    assert checks.shortened


def test_a_short_report_is_listed_whole() -> None:
    member = MemberCheck(
        extraction=MEMBER,
        written_against=None,
        status=MemberCheckStatus.FAILED,
        terms=TermsOutcome.PASSED,
        shapes=ShapesOutcome.FAILED,
        problems=(MemberProblem(statement=None, reason="A person needs a name."),),
    )

    checks = _report(_consistency(_finding("Ada")), member)

    assert not checks.shortened
    assert checks.members == (member,)
    assert checks.consistency == _consistency(_finding("Ada"))
