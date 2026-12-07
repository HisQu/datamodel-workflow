"""Batch plans (workflows.md W-14): whole, grouped and split units; the head repeats and no
regest is lost or doubled; an unfittable regest is reported, not dropped; the same input gives
the same digest. Vita assembly is knowledge data's (tests/data/knowledge/test_vita_assembly.py).
Fictional vitae only."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.threads.extraction_planning import (
    PlanBudget,
    PlanSegment,
    PlanVita,
    Unplannable,
    plan_batches,
)

BUDGET: Final = PlanBudget(
    context_tokens=1000,
    prefix_tokens=200,
    output_tokens=200,
    earlier_context_tokens=100,
    batch_size=2,
)
"""600 tokens for the entries of one call; 500 for a later part."""


def _vita(name: str, regests: list[int], *, head: int = 50, complexity: float = 1.0) -> PlanVita:
    return PlanVita(
        vita=f"{name}@{'b' * 40}",
        head=PlanSegment(f"{name}#head", head),
        regests=tuple(PlanSegment(f"{name}#regest.{n}", t) for n, t in enumerate(regests, 1)),
        complexity=complexity,
    )


def test_small_vitae_share_a_call_up_to_the_batch_size_and_budget() -> None:
    plan = plan_batches([_vita("a", [100]), _vita("b", [100]), _vita("c", [100])], BUDGET)

    assert [[v.vita.split("@")[0] for v in unit.vitae] for unit in plan.units] == [
        ["a", "b"],
        ["c"],
    ]
    assert plan.units[0].reason == "several small vitae"
    assert not plan.unplannable


def test_a_long_vita_splits_at_regest_boundaries_with_its_head_repeated() -> None:
    vita = _vita("long", [200, 200, 200, 200, 200])

    plan = plan_batches([vita], BUDGET)

    parts = [unit.vitae[0] for unit in plan.units]
    assert [part.part for part in parts] == [1, 2, 3]
    assert all(part.parts == 3 and part.head == "long#head" for part in parts)
    covered = [regest for part in parts for regest in part.regests]
    assert covered == [r.reference for r in vita.regests]  # in order, each exactly once
    assert [unit.depends_on for unit in plan.units] == [(), ("u1",), ("u2",)]
    assert all(unit.estimated_tokens <= BUDGET.context_tokens for unit in plan.units)


def test_a_complexity_hint_makes_a_vita_split_that_would_otherwise_fit() -> None:
    assert len(plan_batches([_vita("v", [100, 100, 100])], BUDGET).units) == 1
    assert len(plan_batches([_vita("v", [100, 100, 100], complexity=2.0)], BUDGET).units) == 2


def test_a_regest_that_cannot_fit_is_reported_and_planned_for_no_call() -> None:
    plan = plan_batches([_vita("huge", [100, 900]), _vita("small", [100])], BUDGET)

    assert [u.vitae[0].vita.split("@")[0] for u in plan.units] == ["small"]
    (problem,) = plan.unplannable
    assert isinstance(problem, Unplannable)
    assert "huge#regest.2" in problem.reason


def test_the_same_input_gives_the_same_plan_and_digest() -> None:
    vitae = [_vita("a", [100]), _vita("b", [300, 300, 300])]

    first, again = plan_batches(vitae, BUDGET), plan_batches(list(vitae), BUDGET)

    assert first == again
    assert first.digest == again.digest
    assert first.digest != plan_batches(vitae, PlanBudget(1200, 200, 200, 100, 2)).digest


def test_a_batch_size_below_one_is_refused() -> None:
    with pytest.raises(ValueError, match="batch_size"):
        plan_batches([], PlanBudget(1000, 100, 100, 100, 0))
