"""Spec: R-9 and FR-VERSION-5, as the F143 lead found on 3 Nov: the review list shows a
check that passed at the base and fails at the head once, through the row's check status,
not again as a conflict. The conflict check counts its regressions apart from its other
findings, beside the complete counts; the list entry counts the conflicts besides them; the
conflict check itself keeps every finding. A conflict check stored with no regressions writes
no regression counts, so a server from before this change still reads it; one stored before
reads as having none. In-memory records; fictional items."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.conflicts.findings import CheckRegression, conflict_outcome
from dmw.content.conflicts.model import ConflictCheckId, ConflictCheckRun, ConflictRules
from dmw.content.domain.project_items import CheckRun, CheckRunId
from dmw.content.persistence.conflict_checks_mongo import _document, _run
from dmw.content.public.project import CreateItem, OntologyModuleContent
from dmw.content.public.reviews import (
    ConflictFinding,
    ConflictLevel,
    FindingKind,
    TermChangeKind,
    no_author,
)
from dmw.kernel.checks import CheckKind, CheckResult, CheckStatus
from dmw.kernel.ids import ChangeSetId, CollectionId, ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.public.project import ChangeSetView
    from tests.content.in_memory_records import InMemoryContentRecords

AUTHOR: Final = UserId.generate()
RULES: Final = ConflictRules(
    rules_version="1",
    term_levels=dict.fromkeys(TermChangeKind, ConflictLevel.CONFLICT),
    check_regressed=ConflictLevel.CONFLICT,
    unused_term_changed=ConflictLevel.INFO,
)
SHAPES_CHECK: Final = "fictional-shapes-check"
REGRESSED: Final = CheckRegression(check_id=SHAPES_CHECK, item=None)
TERM_USED: Final = ConflictFinding(
    level=ConflictLevel.CONFLICT,
    kind=FindingKind.TERM_USED,
    item=None,
    term=f"{FICTIONAL_NAMESPACE}Monk",
    term_change_kinds=(TermChangeKind.REMOVED,),
    renamed_to=None,
    via=None,
    check_id=None,
)


def test_the_conflict_check_counts_its_regressions_apart_and_keeps_every_finding() -> None:
    outcome = conflict_outcome(
        [], [], [REGRESSED], rules=RULES, maximum_listed=100, additional_findings=[TERM_USED]
    )

    assert outcome.counts[ConflictLevel.CONFLICT] == 2, "the counts stay complete"
    assert outcome.regression_counts[ConflictLevel.CONFLICT] == 1
    assert {finding.kind for finding in outcome.findings} == {
        FindingKind.TERM_USED,
        FindingKind.CHECK_REGRESSED,
    }


def _stored(regressions: Sequence[CheckRegression]) -> ConflictCheckRun:
    return ConflictCheckRun(
        conflict_check_id=ConflictCheckId.generate(),
        change_set_id=ChangeSetId.generate(),
        version=CollectionVersionRef(
            collection_id=CollectionId.generate(), commit=GitObjectId("1" * 40)
        ),
        base_commit=GitObjectId("2" * 40),
        ran_at=datetime(2026, 11, 3, tzinfo=UTC),
        rules=RULES,
        outcome=conflict_outcome([], [], regressions, rules=RULES, maximum_listed=100),
        base_checked=True,
    )


def test_stored_regression_counts_read_back_and_none_are_written_without_regressions() -> None:
    with_one = _document(_stored([REGRESSED])).to_document()
    assert _run(with_one).outcome.regression_counts[ConflictLevel.CONFLICT] == 1

    without = _document(_stored([])).to_document()
    assert "regression_counts" not in without, "a server from before this change reads it"
    assert _run(without).outcome.regression_counts.get(ConflictLevel.CONFLICT, 0) == 0


async def _change_set(content: ContentModule) -> tuple[ProjectId, ChangeSetView]:
    project = ProjectId.generate()
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional module",
        edits=[
            CreateItem(
                OntologyModuleContent(
                    kind="ontology_module",
                    name="Fictional core",
                    turtle=PREFIXES + 'ex:Monk a owl:Class ; rdfs:label "Monk"@en .\n',
                )
            )
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    return project, view


async def _listed_with(
    content: ContentModule,
    records: InMemoryContentRecords,
    *,
    additional: Sequence[ConflictFinding],
) -> tuple[CheckStatus | None, int | None]:
    """The review list row of a change set whose shapes check regressed at its head, with
    `additional` conflicts beside it: its check status and its counted conflicts."""
    project, view = await _change_set(content)
    change_set_id, head = view.record.change_set_id, view.diff.head
    checked = await records.check_runs.latest_for(change_set_id, head)
    assert checked is not None
    failing = CheckResult(
        check_id=SHAPES_CHECK,
        kind=CheckKind.SHAPES,
        status=CheckStatus.FAILED,
        summary="",
        cannot_run_reason=None,
        findings=(),
        finding_count=1,
        solution_count=0,
    )
    await records.check_runs.insert(
        CheckRun(
            check_run_id=CheckRunId.generate(),
            change_set_id=change_set_id,
            version=checked.version,
            ran_at=datetime(2026, 11, 3, tzinfo=UTC),
            report=replace(checked.report, results=(*checked.report.results, failing)),
            process_report=checked.process_report,
        )
    )
    conflicts = await records.conflict_checks.latest_for(change_set_id, head)
    assert conflicts is not None
    await records.conflict_checks.insert(
        replace(
            conflicts,
            conflict_check_id=ConflictCheckId.generate(),
            rules=RULES,
            outcome=conflict_outcome(
                [],
                [],
                [REGRESSED],
                rules=RULES,
                maximum_listed=100,
                additional_findings=additional,
            ),
        )
    )

    async def nothing_covered(
        project_id: ProjectId, touched: Sequence[ItemLocation]
    ) -> frozenset[ItemLocation]:
        del project_id, touched
        return frozenset()

    entry = await content.reviews.list_entry(
        project, view.record, AUTHOR, nothing_covered, second_reviewer_required=no_author
    )
    counts = entry.conflict_counts
    return entry.check_status, None if counts is None else counts.get(ConflictLevel.CONFLICT, 0)


@pytest.mark.asyncio
async def test_a_regressed_check_alone_is_a_failing_check_on_the_row_not_a_conflict(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    status, conflicts = await _listed_with(content_module, content_records, additional=())

    assert status is CheckStatus.FAILED
    assert conflicts == 0


@pytest.mark.asyncio
async def test_a_used_term_beside_a_regressed_check_is_one_conflict(
    content_module: ContentModule, content_records: InMemoryContentRecords
) -> None:
    status, conflicts = await _listed_with(content_module, content_records, additional=(TERM_USED,))

    assert status is CheckStatus.FAILED
    assert conflicts == 1
