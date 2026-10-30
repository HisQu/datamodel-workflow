"""What a merge must acknowledge at a head (reviews.md R-3, Q-40): a model question the change
set adds or changes that checks nothing (`not_checked`) needs the acknowledgement, as checks
that did not run do (D-2, 30 Oct); a question it leaves alone does not, and neither does a
process question, which is asked on demand by design (PG-4). Pure; fictional IDs."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import Final

from dmw.content.domain.project_items import CheckRun, CheckRunId
from dmw.content.project.item_kinds import ItemLocation, ProjectItemKind
from dmw.content.reviews.rules import open_findings
from dmw.kernel.checks import CheckKind, CheckReport, CheckResult, CheckStatus
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef

HEAD: Final = GitObjectId("2" * 40)


def _question(item: ItemId, status: CheckStatus) -> CheckResult:
    return CheckResult(
        check_id=str(VersionRef(item_id=item, version=HEAD)),
        kind=CheckKind.COMPETENCY_QUESTION,
        status=status,
        summary="",
        cannot_run_reason=None,
        findings=(),
        finding_count=0,
        solution_count=0,
    )


def _report(*results: CheckResult) -> CheckReport:
    return CheckReport(
        engine="", asserted_triple_count=0, inferred_triple_count=None, results=results
    )


def _run(*results: CheckResult, process: tuple[CheckResult, ...] = ()) -> CheckRun:
    return CheckRun(
        check_run_id=CheckRunId.generate(),
        change_set_id=ChangeSetId.generate(),
        version=CollectionVersionRef(collection_id=CollectionId.generate(), commit=HEAD),
        ran_at=datetime(2026, 10, 30, tzinfo=UTC),
        report=_report(*results),
        process_report=_report(*process),
    )


def test_a_question_the_change_brings_that_checks_nothing_needs_the_acknowledgement() -> None:
    added, left_alone, checked, process = (ItemId.generate() for _ in range(4))
    run = _run(
        _question(added, CheckStatus.NOT_CHECKED),
        _question(left_alone, CheckStatus.NOT_CHECKED),
        _question(checked, CheckStatus.PASSED),
        process=(_question(process, CheckStatus.NOT_CHECKED),),
    )
    touched = [
        ItemLocation(kind=ProjectItemKind.COMPETENCY_QUESTION, item_id=item)
        for item in (added, checked, process)
    ]

    findings = open_findings(run, None, touched=touched)
    untouched = open_findings(run, None)

    assert findings.unchecked_question_ids == (run.report.results[0].check_id,)
    assert untouched.unchecked_question_ids == ()
    settled = replace(findings, check_run_missing=False, conflict_check_missing=False)
    assert settled.any
    assert not replace(settled, unchecked_question_ids=()).any
