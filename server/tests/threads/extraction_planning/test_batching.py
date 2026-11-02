"""Batch plans and vita assembly (workflows.md W-14): whole, grouped and split units; the head
repeats and no regest is lost or doubled; an unfittable regest is reported, not dropped; the
same input gives the same digest; assembly merges identical statements, keeps all their
evidence and stays partial while a part is missing. Fictional vitae only."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.kernel.checks import ClaimKind
from dmw.threads.domain.turn_entries import InstanceEvidence, InstanceStatement
from dmw.threads.extraction_planning import (
    PartOutput,
    PlanBudget,
    PlanSegment,
    PlanVita,
    Unplannable,
    assemble_vita,
    plan_batches,
)

DOCUMENT: Final = "0192f0c1-0000-7000-8000-000000000001@" + "a" * 40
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


def _statement(triple: str, quote: str, start: int, note: str = "") -> InstanceStatement:
    return InstanceStatement(
        triples=(triple,),
        evidence=(
            InstanceEvidence(segment=f"{DOCUMENT}#head", start=start, end=start + 3, quote=quote),
        ),
        note=note,
    )


def test_assembly_merges_identical_statements_keeps_every_evidence_and_the_origin() -> None:
    ada = "<urn:dmw:entity:ada> <http://x/p> <http://x/q> ."
    bob = "<urn:dmw:entity:bob> <http://x/p> <http://x/q> ."
    first = PartOutput("u1", "t#5", (_statement(ada, "Ada", 0), _statement(bob, "Bob", 10)))
    second = PartOutput("u2", "t#9", (_statement(ada, "Ada", 40, note="again"),))

    assembled = assemble_vita("v", ["u1", "u2"], [first, second])

    assert assembled.complete
    assert len(assembled.statements) == 2
    merged = next(s for s in assembled.statements if ada in s.triples)
    assert [e.start for e in merged.evidence] == [0, 40]
    assert merged.note == "again"
    assert assembled.membership[0] == ("t#5", "t#9")
    assert assembled.membership[1] == ("t#5",)
    assert assemble_vita("v", ["u1", "u2"], [first, second]).digest == assembled.digest


@pytest.mark.parametrize(
    ("claims", "merged"),
    [
        ((ClaimKind.EXPLICIT, ClaimKind.INTERPRETIVE), ClaimKind.INTERPRETIVE),
        ((ClaimKind.UNRESOLVED, ClaimKind.EXPLICIT), ClaimKind.UNRESOLVED),
        ((ClaimKind.INTERPRETIVE, ClaimKind.UNRESOLVED), ClaimKind.INTERPRETIVE),
        ((ClaimKind.EXPLICIT, ClaimKind.EXPLICIT), ClaimKind.EXPLICIT),
    ],
)
def test_a_merged_statement_keeps_its_strongest_claim(
    claims: tuple[ClaimKind, ClaimKind], merged: ClaimKind
) -> None:
    """R6: assembly never makes an interpretive claim look explicit, so the vita's checks
    and its acceptance still see it; the claim is part of the assembled digest."""
    ada = "<urn:dmw:entity:ada> <http://x/p> <http://x/q> ."
    first, second = (
        _statement(ada, "Ada", start).model_copy(update={"claim": claim})
        for start, claim in zip((0, 40), claims, strict=True)
    )
    parts = [PartOutput("u1", "t#5", (first,)), PartOutput("u2", "t#9", (second,))]

    assembled = assemble_vita("v", ["u1", "u2"], parts)

    assert [statement.claim for statement in assembled.statements] == [merged]
    explicit = assemble_vita(
        "v",
        ["u1", "u2"],
        [
            PartOutput(part.unit, part.output, (_statement(ada, "Ada", start),))
            for part, start in zip(parts, (0, 40), strict=True)
        ],
    )
    assert (explicit.digest == assembled.digest) is (merged is ClaimKind.EXPLICIT)


def test_a_vita_stays_partial_until_every_required_part_has_an_output() -> None:
    only = PartOutput(
        "u1", "t#5", (_statement("<urn:dmw:entity:a> <http://x/p> <http://x/q> .", "A", 0),)
    )

    partial = assemble_vita("v", ["u1", "u2"], [only])

    assert not partial.complete
    assert partial.missing_units == ("u2",)
