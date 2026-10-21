"""The comparison's verdicts on invented side runs: which side adds a finding, and when a
difference is only the effect of an inconsistent graph."""

from __future__ import annotations

from dmw_check_ab.compare import Outcome, compare, truth
from dmw_check_ab.fixtures import fixture_by_id
from dmw_check_ab.results import Cost, SideRun, Verdict

CLASS_C = "http://example.invalid/ab#C"
CLASS_D = "http://example.invalid/ab#D"


def _run(
    side: str,
    *,
    consistent: bool | None = True,
    classes: tuple[str, ...] = (),
    inferred: int | None = None,
    failure: str | None = None,
) -> SideRun:
    return SideRun(
        case_id="case",
        side=side,
        verdict=Verdict(
            consistent=consistent,
            unsatisfiable_classes=classes,
            asserted_triples=10,
            inferred_triples=inferred,
        ),
        cost=Cost(wall_seconds=0.1),
        failure=failure,
    )


def _outcomes(rows: tuple[object, ...]) -> dict[str, Outcome]:
    return {row.topic: row.outcome for row in rows}  # type: ignore[attr-defined]


def test_nrese_adds_an_unsatisfiable_class_dmw_cannot_see() -> None:
    rows = compare(_run("dmw"), _run("draft", classes=(CLASS_C,)), None, inferred_baseline=0)

    outcomes = _outcomes(rows)
    assert outcomes["unsatisfiable classes, draft check (DL classification)"] is Outcome.NRESE_ADDS
    assert outcomes["consistency, OWL 2 RL"] is Outcome.SAME


def test_a_list_of_every_class_from_an_inconsistent_graph_is_explained() -> None:
    rows = compare(
        _run("dmw", consistent=False),
        _run("draft", consistent=False, classes=(CLASS_C, CLASS_D)),
        None,
        inferred_baseline=0,
    )

    (unsatisfiable,) = [row for row in rows if row.topic.startswith("unsatisfiable")]
    assert "inconsistent" in unsatisfiable.note


def test_dl_inconsistency_only_the_repository_route_shows_is_nrese_adding() -> None:
    rows = compare(_run("dmw"), None, _run("repository", consistent=False), inferred_baseline=0)

    assert _outcomes(rows)["consistency, OWL 2 DL"] is Outcome.NRESE_ADDS


def test_inferred_counts_are_compared_after_removing_nreses_axiomatic_triples() -> None:
    rows = compare(_run("dmw", inferred=5), _run("draft", inferred=37), None, inferred_baseline=32)

    assert _outcomes(rows)["inferred triples"] is Outcome.SAME


def test_a_failed_arm_is_not_compared() -> None:
    rows = compare(_run("dmw"), _run("draft", failure="timeout"), None, inferred_baseline=0)

    assert rows == ()


def test_truth_marks_the_side_that_misses_a_dl_inconsistency() -> None:
    fixture = fixture_by_id("dl-inconsistent-instance")

    rows = truth(
        fixture,
        _run("dmw"),
        _run("draft"),
        _run("repository", consistent=False, classes=(CLASS_C,)),
    )

    dl = next(row for row in rows if row.topic == "consistency, DL")
    assert (dl.dmw, dl.nrese_draft, dl.nrese_repository) == ("wrong", "wrong", "right")
    assert all("unsatisfiable" not in row.topic for row in rows)
