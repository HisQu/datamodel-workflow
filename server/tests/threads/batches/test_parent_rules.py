"""Spec (workflow-design-proposal.md §6, §10.2 E4): a change to a reviewed part invalidates
what depends on it, so an assembly holding it is not complete; and a vita in one unit takes
one decision, not two. The pure rules, without a database."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.content.public.process import BatchUnit, BatchUnitVita
from dmw.threads.batches.domain.parent import parent_creation_key, stale_units
from dmw.threads.batches.domain.settings import HumanStepHandling, skips_human_steps

_SPLIT: Final = {"u1": (), "u2": ("u1",), "u3": ()}
"""One vita split into u1 then u2 (u2 made from u1), and a whole vita in u3."""
_FIRST: Final = "0192f0c1-0000-7000-8000-00000000aaaa#5"
_REVISED: Final = "0192f0c1-0000-7000-8000-00000000aaaa#9"
_SECOND: Final = "0192f0c1-0000-7000-8000-00000000bbbb#5"
_THIRD: Final = "0192f0c1-0000-7000-8000-00000000cccc#5"


def test_current_parts_are_not_stale() -> None:
    named = {"u1": _FIRST, "u2": _SECOND, "u3": _THIRD}
    made_from = {"u2": (_FIRST,)}
    assert stale_units(_SPLIT, named, named, made_from) == frozenset()


def test_a_revised_part_and_the_part_made_from_it_are_stale() -> None:
    """u1's review changed its output after the assembly named it: u1 is stale, and so is
    u2, which was made from u1's old output. The independent u3 is not."""
    named = {"u1": _FIRST, "u2": _SECOND, "u3": _THIRD}
    current = {"u1": _REVISED, "u2": _SECOND, "u3": _THIRD}
    assert stale_units(_SPLIT, named, current, {"u2": (_FIRST,)}) == {"u1", "u2"}


def test_a_part_made_from_an_old_predecessor_stays_stale_after_reassembly() -> None:
    """Assembled again with u1's revised output named, u2 still came from the old u1."""
    named = {"u1": _REVISED, "u2": _SECOND, "u3": _THIRD}
    current = {"u1": _REVISED, "u2": _SECOND, "u3": _THIRD}
    assert stale_units(_SPLIT, named, current, {"u2": (_FIRST,)}) == {"u2"}


def test_staleness_passes_through_an_unnamed_middle_part() -> None:
    """u0 → u1 → u2, with only u2 named: u0 changed after u1 was made from it."""
    chain = {"u0": (), "u1": ("u0",), "u2": ("u1",)}
    current = {"u0": _REVISED, "u1": _FIRST, "u2": _SECOND}
    made_from = {"u1": ("old-u0#1",), "u2": (_FIRST,)}
    assert stale_units(chain, {"u2": _SECOND}, current, made_from) == {"u1", "u2"}


def test_one_batch_per_run_unit_workflow_plan_and_intent() -> None:
    """A rerun with the same plan, Workflow and intent finds the same batch, so no
    completed call is made again; another research intent is other work (R4)."""
    run, workflow, plan = "run", "unit@1", "sha256-jcs:" + "0" * 64
    same = parent_creation_key(run, workflow, plan, {})
    assert same == parent_creation_key(run, workflow, plan, {})
    intent = parent_creation_key(run, workflow, plan, {"intent": "Offices"})
    assert intent == parent_creation_key(run, workflow, plan, {"intent": "Offices"})
    assert len({same, intent, parent_creation_key(run, workflow, plan, {"intent": "Places"})}) == 3


def _unit(parts: int) -> BatchUnit:
    return BatchUnit(
        unit="u1",
        vitae=(
            BatchUnitVita(
                vita="0192f0c1-0000-7000-8000-000000000001@" + "a" * 40,
                head="0192f0c1-0000-7000-8000-000000000001@" + "a" * 40 + "#head.1",
                regests=("0192f0c1-0000-7000-8000-000000000001@" + "a" * 40 + "#regest.1",),
                part=1,
                parts=parts,
                head_role="context",
            ),
        ),
        depends_on=(),
        estimated_tokens=10,
        reason="fictional",
    )


@pytest.mark.parametrize(
    ("handling", "parts", "vita_review_follows", "skips"),
    [
        (HumanStepHandling.QUEUE, 1, True, True),
        (HumanStepHandling.QUEUE, 2, True, False),
        (HumanStepHandling.QUEUE, 1, False, False),
        (HumanStepHandling.SKIP, 2, False, True),
    ],
)
def test_a_whole_vita_unit_leaves_its_review_to_the_vita_review(
    handling: HumanStepHandling, parts: int, *, vita_review_follows: bool, skips: bool
) -> None:
    """One decision for a vita in one unit; a split vita's parts keep their own reviews;
    a batch nobody reviews afterwards keeps its setting."""
    assert (
        skips_human_steps(handling, _unit(parts), vita_review_follows=vita_review_follows) is skips
    )
