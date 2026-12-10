"""RG's model version checked as a change set checks it (D-06, H-01, X-05): its competency
questions run on fictional test data and pass, its test data that must fail shows that its
shape fires, and questions without a query yet are not checked, never passed. Fictional test
data only; Daniel's modules are the model."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.checks import CheckKind, CheckStatus
from tests.seed.seed_checks import model_report
from tests.support import clear_dmw_environment

if TYPE_CHECKING:
    from dmw.kernel.checks import CheckReport

RUNNABLE_QUESTIONS: Final = frozenset(
    {
        "Which petitions were made on behalf of someone other than the petitioner, and by whom?",
        "Which notice claims carry a dating fragment, and which events do those claims assert?",
    }
)


# One worker checks RG's model for all of them; spread, each ran it (23 s).
pytestmark = pytest.mark.xdist_group("rg_checks")


UPGRADE: Final = "rg/rg-derived/rg-stack-upgrade"
DANIELS_IMPORT: Final = "rg/rg-derived/rg-daniel-import"


@pytest.fixture(
    scope="module",
    params=[(), (UPGRADE,), (UPGRADE, DANIELS_IMPORT)],
    ids=["rg", "upgraded", "daniels-import"],
)
def report(request: pytest.FixtureRequest) -> CheckReport:
    """RG's model as the seed holds it, after the targeted seed `rg-stack-upgrade` loaded
    (Daniel's FCO 0.12.1, FCX 0.6.0 and RGO 0.17.1 with the RG items that follow them), and
    after `rg-daniel-import` loaded on top (his extraction shapes and derivation rules, and his
    corrected runs as the worked vitae): all must merge."""
    # Module scope runs before the autouse `isolated_environment`, so it keeps the
    # environment out itself.
    with pytest.MonkeyPatch.context() as monkeypatch:
        clear_dmw_environment(monkeypatch)
        return model_report("rg", moved_by=request.param)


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
        "A fictional regest date without its parts (test data that must fail)": (
            CheckStatus.PASSED
        ),
    }
