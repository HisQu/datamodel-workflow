"""RG's model version checked as a change set checks it (D-06, H-01, X-05): its competency
questions run on fictional test data and pass, its test data that must fail shows that its
shape fires, and questions without a query yet are not checked, never passed. The request
is built by the content module's own builder from the seed's item files, with the DMW
library's model checks. Fictional test data only; Daniel's modules are the model."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.project.check_requests import (
    CHECKED_ITEM_KINDS,
    CheckedItemFile,
    version_checks,
)
from dmw.content.project.item_contents import CheckedGraph
from dmw.data import build_check_engine
from dmw.kernel.checks import CheckKind, CheckStatus
from dmw.kernel.refs import VersionRef
from dmw.seeding import read_process_seed
from tests.content.conftest import settings_for

if TYPE_CHECKING:
    from dmw.kernel.checks import CheckReport
    from dmw.seeding.process_seed import ProcessSeed

SEED: Final = Path(__file__).resolve().parents[2] / "seed"
RUNNABLE_QUESTIONS: Final = frozenset(
    {
        "Which petitions were made on behalf of someone other than the petitioner, and by whom?",
        "Which notice claims carry a dating fragment, and which events do those claims assert?",
    }
)


def _items(seed: ProcessSeed) -> list[CheckedItemFile]:
    return [
        CheckedItemFile(
            kind=item.file.content.item_kind,
            item_id=item.file.item_id,
            reference=str(VersionRef.parse(f"{item.file.item_id}@{item.blob}")),
            content=item.path.read_bytes(),
        )
        for item in seed.items
        if item.file.content.item_kind in CHECKED_ITEM_KINDS
    ]


@pytest.fixture(scope="module")
def report(tmp_path_factory: pytest.TempPathFactory) -> CheckReport:
    library = version_checks(_items(read_process_seed(SEED / "library")))
    request = version_checks(_items(read_process_seed(SEED / "rg"))).model_request(
        library_checks=library.graph_checks(CheckedGraph.MODEL)
    )
    engine = build_check_engine(settings_for(tmp_path_factory.mktemp("rg")).data.checks)

    async def run() -> CheckReport:
        engine.start()
        try:
            return await engine.run_checks(request)
        finally:
            await engine.stop()

    return asyncio.run(run())


def test_rg_merges_with_no_failing_or_unrunnable_check(report: CheckReport) -> None:
    # Spec: H-01; seeding: a seed's change set merges only without open findings.
    open_results = [
        f"{result.title or result.check_id}: {result.summary}"
        for result in report.results
        if result.status in {CheckStatus.FAILED, CheckStatus.CANNOT_RUN}
    ]
    assert open_results == []


def test_rgs_runnable_questions_pass_and_the_others_are_not_checked(report: CheckReport) -> None:
    # Spec: D-06: RG's questions run and pass or fail; H-01: one without a query never passes.
    questions = {
        result.title: result.status
        for result in report.results
        if result.kind is CheckKind.COMPETENCY_QUESTION
    }
    assert {title for title, status in questions.items() if status is CheckStatus.PASSED} == (
        RUNNABLE_QUESTIONS
    )
    assert set(questions.values()) == {CheckStatus.PASSED, CheckStatus.NOT_CHECKED}


def test_rgs_test_data_conforms_or_trips_exactly_its_shape(report: CheckReport) -> None:
    # Spec: X-05: test data that must fail shows that the shape fires.
    test_data = {
        result.title: result.status
        for result in report.results
        if result.kind is CheckKind.TEST_DATA
    }
    assert test_data == {
        "Two fictional petitions (test data)": CheckStatus.PASSED,
        "A fictional claim without its source (test data that must fail)": CheckStatus.PASSED,
    }
