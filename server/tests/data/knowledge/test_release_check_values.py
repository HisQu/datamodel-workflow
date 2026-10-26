"""A release's check report keeps to one byte budget (D4): it is stored with its version and
sent whole in a refusal, while the checkers quote data of any length. Statuses, counts,
summaries and rule sets stay complete; shortened and left-out texts are marked."""

from __future__ import annotations

from typing import Final

from dmw.data import MemberCheck, MemberCheckStatus, MemberProblem, ReleaseChecks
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


def _consistency(*findings: CheckFinding) -> CheckReport:
    return CheckReport(
        engine="fictional engine",
        asserted_triple_count=3,
        inferred_triple_count=5,
        results=(
            CheckResult(
                check_id="consistency",
                kind=CheckKind.CONSISTENCY,
                status=CheckStatus.FAILED,
                summary=f"{len(findings)} contradictions found by the OWL 2 RL subset (8 rules).",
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


def _report(consistency: CheckReport, *members: MemberCheck) -> ReleaseChecks:
    return ReleaseChecks.of(fictional.CONTENT_VERSION, (), members, consistency)


def test_one_finding_quoting_a_huge_literal_is_shortened_and_its_evidence_marked() -> None:
    """The review's case: one contradiction naming a 100,000-character literal made a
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


def test_the_budget_lists_a_prefix_and_keeps_every_status_and_count() -> None:
    """Consistency findings first, then the members' reasons, until the budget is spent."""
    many = _report(_consistency(*(_finding("y" * 1500) for _ in range(100))))
    (result,) = many.consistency.results
    failing = _report(
        _consistency(),
        *(
            MemberCheck(
                extraction=f"{fictional.THREAD}#{entry}",
                written_against=fictional.CONTENT_VERSION,
                status=MemberCheckStatus.FAILED,
                problems=(MemberProblem(statement=0, reason="z" * 3000),),
            )
            for entry in range(1, 400)
        ),
    )

    assert many.shortened
    assert 0 < len(result.findings) < result.finding_count == 100
    assert len(many.model_dump_json().encode()) < MAXIMUM_LISTED_BYTES + 100_000
    assert failing.shortened
    assert [member.status for member in failing.members] == [MemberCheckStatus.FAILED] * 399
    assert failing.members[0].problems[0].reason.endswith("[shortened from 3,000 characters]")
    assert failing.members[-1].problems == (), "its reason no longer fits the budget"
    assert len(failing.model_dump_json().encode()) < MAXIMUM_LISTED_BYTES + 100_000


def test_a_short_report_is_listed_whole() -> None:
    member = MemberCheck(
        extraction=MEMBER,
        written_against=None,
        status=MemberCheckStatus.FAILED,
        problems=(MemberProblem(statement=None, reason="A person needs a name."),),
    )

    checks = _report(_consistency(_finding("Ada")), member)

    assert not checks.shortened
    assert checks.members == (member,)
    assert checks.consistency == _consistency(_finding("Ada"))
