"""A release's check report keeps to one byte budget (D4): it is stored with its version and
sent whole in a refusal, while the checkers quote data of any length. The budget counts the
JSON the report really takes; statuses, counts and rule sets stay complete; summaries are
kept but cut like any long text; shortened and left-out texts are marked."""

from __future__ import annotations

from dataclasses import replace
from typing import Final

import pytest

from dmw.data import (
    MemberCheck,
    MemberCheckStatus,
    MemberProblem,
    ReleaseChecks,
    ShapesOutcome,
    TermsOutcome,
)
from dmw.data.knowledge.domain.release_report_budget import MAXIMUM_LISTED_BYTES, MAXIMUM_TEXT
from dmw.kernel.checks import (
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

LONG: Final = "x" * 100_000
EX: Final = "http://example.invalid/fictional#"
MEMBER: Final = f"{fictional.THREAD}#7"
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


def _failing(count: int, reason: str) -> tuple[MemberCheck, ...]:
    return tuple(
        MemberCheck(
            extraction=f"{fictional.THREAD}#{entry}",
            written_against=fictional.CONTENT_VERSION,
            status=MemberCheckStatus.FAILED,
            terms=TermsOutcome.FAILED,
            shapes=ShapesOutcome.PASSED,
            problems=(MemberProblem(statement=0, reason=reason),),
        )
        for entry in range(1, count + 1)
    )


def _report(consistency: CheckReport, *members: MemberCheck) -> ReleaseChecks:
    return ReleaseChecks.of(fictional.CONTENT_VERSION, members, NO_SHAPES, consistency)


def _listed_bytes(checks: ReleaseChecks) -> int:
    """What the listed texts add to the stored JSON: the report against the same report with
    every finding, reason and summary emptied."""
    skeleton = checks.model_copy(
        update={
            "members": tuple(m.model_copy(update={"problems": ()}) for m in checks.members),
            "consistency": replace(
                checks.consistency,
                results=tuple(
                    replace(r, findings=(), summary="") for r in checks.consistency.results
                ),
            ),
        }
    )
    return len(checks.model_dump_json().encode()) - len(skeleton.model_dump_json().encode())


def test_one_finding_quoting_a_huge_literal_is_shortened_and_its_evidence_marked() -> None:
    """The first review's case: one contradiction naming a 100,000-character literal made a
    302 KB refusal."""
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
def test_the_budget_is_the_stored_json_however_texts_encode(unit: str) -> None:
    """The second review's case: counted as characters, 262,000 bytes of U+0001 became a
    1,650,194-byte report, because JSON writes each as `\\u0001`."""
    checks = _report(
        _consistency(*(_finding(unit * 1500) for _ in range(100)), summary=unit * 3000),
        *_failing(399, unit * 3000),
    )

    assert checks.shortened
    assert _listed_bytes(checks) <= MAXIMUM_LISTED_BYTES
    (result,) = checks.consistency.results
    assert result.finding_count == 100
    assert [member.status for member in checks.members] == [MemberCheckStatus.FAILED] * 399
    assert checks.members[-1].problems == (), "its reason no longer fits the budget"


def test_the_budget_lists_a_prefix_and_keeps_every_status_and_count() -> None:
    """Consistency findings first, then the members' reasons, until the budget is spent."""
    many = _report(_consistency(*(_finding("y" * 1500) for _ in range(100))))
    (result,) = many.consistency.results
    failing = _report(_consistency(), *_failing(399, "z" * 3000))

    assert many.shortened
    assert 0 < len(result.findings) < result.finding_count == 100
    assert failing.shortened
    assert [member.status for member in failing.members] == [MemberCheckStatus.FAILED] * 399
    assert failing.members[0].problems[0].reason.endswith("[shortened from 3,000 characters]")
    assert failing.members[-1].problems == (), "its reason no longer fits the budget"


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
