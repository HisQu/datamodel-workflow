"""The fixtures' known answers hold for DMW's engine: the harness judges NRESE against them,
so they must be right about the side that is not under test."""

from __future__ import annotations

import pytest

from dmw_check_ab.dmw_runner import run
from dmw_check_ab.fixtures import FIXTURES, Fixture

SMALL = tuple(fixture for fixture in FIXTURES if not fixture.fixture_id.startswith("closure-"))
RL_GAPS = {"rl-unsat-intersection": "reasonable 0.4.4 derives no scm-int (D subClassOf A, B)"}
"""RL-visible findings DMW's engine does not make, and why. If one starts to be found, the
test fails: update the note and the research note."""


@pytest.mark.parametrize("fixture", SMALL, ids=lambda fixture: fixture.fixture_id)
def test_dmw_finds_what_owl_2_rl_shows(fixture: Fixture) -> None:
    verdict = run(fixture.fixture_id, "engine").verdict

    assert verdict.complete
    assert verdict.consistent is fixture.rl_consistent
    if fixture.rl_consistent:
        expected = frozenset() if fixture.fixture_id in RL_GAPS else fixture.rl_unsatisfiable
        assert set(verdict.unsatisfiable_classes) == expected


def test_the_fixtures_name_the_dl_only_findings_dmw_cannot_make() -> None:
    dl_only = [fixture for fixture in SMALL if fixture.dl_unsatisfiable > fixture.rl_unsatisfiable]

    assert {fixture.fixture_id for fixture in dl_only} == {
        "dl-unsat-union",
        "dl-unsat-existential",
        "dl-unsat-cardinality",
        "dl-inconsistent-instance",
    }
    for fixture in dl_only:
        assert set(run(fixture.fixture_id, "engine").verdict.unsatisfiable_classes) == set()


def test_the_phases_run_gives_the_engines_answer() -> None:
    engine = run("rl-unsat-intersection", "engine")
    phases = run("rl-unsat-intersection", "phases")

    assert phases.verdict == engine.verdict
    assert [phase.name.split(":")[0] for phase in phases.phases][-2:] == [
        "consistency",
        "unsatisfiable classes",
    ]
