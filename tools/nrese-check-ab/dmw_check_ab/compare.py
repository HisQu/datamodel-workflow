"""What differs between the sides on one case, and which side is right where the case has a
known answer. Pure: it reads `SideRun`s and a fixture and returns plain records."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

from dmw_check_ab.results import Record, SideRun

if TYPE_CHECKING:
    from dmw_check_ab.fixtures import Fixture


class Outcome(StrEnum):
    SAME = "same"
    DIFFERS = "differs"
    NRESE_ADDS = "NRESE adds"
    DMW_ADDS = "DMW adds"
    NOT_COMPARABLE = "not comparable"


class Row(Record):
    topic: str
    dmw: str
    nrese: str
    outcome: Outcome
    note: str = ""


class Truth(Record):
    """Each side against the fixture's known answer."""

    topic: str
    expected: str
    dmw: str
    nrese_draft: str
    nrese_repository: str


def compare(
    dmw: SideRun, draft: SideRun | None, repository: SideRun | None, *, inferred_baseline: int
) -> tuple[Row, ...]:
    rows: list[Row] = []
    if draft is not None and draft.failure is None:
        rows.append(_rl_consistency(dmw, draft, repository))
        rows.append(_unsatisfiable(dmw, draft, "draft check (DL classification)"))
        rows.append(_inferred(dmw, draft, inferred_baseline))
    if repository is not None and repository.failure is None:
        rows.append(_dl_consistency(dmw, repository))
        rows.append(_unsatisfiable(dmw, repository, "repository (DL classification)"))
    return tuple(rows)


def _rl_consistency(dmw: SideRun, draft: SideRun, repository: SideRun | None) -> Row:
    same = dmw.verdict.consistent == draft.verdict.consistent
    nrese_rules = repository.verdict.contradiction_rules if repository is not None else ()
    return Row(
        topic="consistency, OWL 2 RL",
        dmw=_flag(dmw.verdict.consistent),
        nrese=_flag(draft.verdict.consistent),
        outcome=Outcome.SAME if same else Outcome.DIFFERS,
        note=f"DMW rules: {', '.join(dmw.verdict.contradiction_rules) or 'none'}; "
        f"NRESE's first rule: {', '.join(nrese_rules) or 'not reported'}",
    )


def _dl_consistency(dmw: SideRun, repository: SideRun) -> Row:
    nrese = repository.verdict.consistent
    if dmw.verdict.consistent == nrese:
        outcome = Outcome.SAME
    elif dmw.verdict.consistent and nrese is False:
        outcome = Outcome.NRESE_ADDS
    else:
        outcome = Outcome.DIFFERS
    return Row(
        topic="consistency, OWL 2 DL",
        dmw=_flag(dmw.verdict.consistent),
        nrese=_flag(nrese),
        outcome=outcome,
        note="; ".join(repository.verdict.notes[:2]),
    )


def _unsatisfiable(dmw: SideRun, other: SideRun, label: str) -> Row:
    ours = set(dmw.verdict.unsatisfiable_classes)
    theirs = set(other.verdict.unsatisfiable_classes)
    inconsistent = other.verdict.consistent is False or dmw.verdict.consistent is False
    if ours == theirs:
        outcome = Outcome.SAME
    elif ours < theirs:
        outcome = Outcome.NRESE_ADDS
    elif theirs < ours:
        outcome = Outcome.DMW_ADDS
    else:
        outcome = Outcome.DIFFERS
    note = (
        "the graph is inconsistent, so a DL reasoner lists every class as unsatisfiable"
        if inconsistent and theirs > ours
        else ""
    )
    return Row(
        topic=f"unsatisfiable classes, {label}",
        dmw=str(len(ours)),
        nrese=str(len(theirs)),
        outcome=outcome,
        note=note,
    )


def _inferred(dmw: SideRun, draft: SideRun, baseline: int) -> Row:
    ours = dmw.verdict.inferred_triples
    reported = draft.verdict.inferred_triples
    if ours is None or reported is None:
        return Row(
            topic="inferred triples",
            dmw=str(ours),
            nrese=str(reported),
            outcome=Outcome.NOT_COMPARABLE,
        )
    theirs = reported - baseline
    return Row(
        topic="inferred triples",
        dmw=str(ours),
        nrese=f"{theirs} ({reported} - {baseline} axiomatic)",
        outcome=Outcome.SAME if ours == theirs else Outcome.DIFFERS,
        note="DMW: closure less asserted, W3C bookkeeping dropped; NRESE: its count less an "
        "empty graph's",
    )


def truth(
    fixture: Fixture, dmw: SideRun, draft: SideRun | None, repository: SideRun | None
) -> tuple[Truth, ...]:
    """Each side against what the fixture is known to be. Unsatisfiable classes are judged
    only on graphs that are consistent in DL, where the list is defined."""

    def consistent(side: SideRun | None, *, expected: bool) -> str:
        if side is None or side.failure is not None:
            return "n/a"
        return "right" if side.verdict.consistent == expected else "wrong"

    rows = [
        Truth(
            topic="consistency, RL",
            expected=_flag(fixture.rl_consistent),
            dmw=consistent(dmw, expected=fixture.rl_consistent),
            nrese_draft=consistent(draft, expected=fixture.rl_consistent),
            nrese_repository="n/a",
        ),
        Truth(
            topic="consistency, DL",
            expected=_flag(fixture.dl_consistent),
            dmw=consistent(dmw, expected=fixture.dl_consistent),
            nrese_draft=consistent(draft, expected=fixture.dl_consistent),
            nrese_repository=consistent(repository, expected=fixture.dl_consistent),
        ),
    ]
    if fixture.dl_consistent:
        rows.append(
            Truth(
                topic="unsatisfiable classes (DL)",
                expected=str(len(fixture.dl_unsatisfiable)),
                dmw=_classes(dmw, fixture.dl_unsatisfiable),
                nrese_draft=_classes(draft, fixture.dl_unsatisfiable),
                nrese_repository=_classes(repository, fixture.dl_unsatisfiable),
            )
        )
    return tuple(rows)


def _classes(side: SideRun | None, expected: frozenset[str]) -> str:
    if side is None or side.failure is not None:
        return "n/a"
    found = set(side.verdict.unsatisfiable_classes)
    if found == expected:
        return "right"
    return f"found {len(found & expected)} of {len(expected)}, {len(found - expected)} extra"


def _flag(value: bool | None) -> str:  # noqa: FBT001 - a tri-state verdict
    return "undecided" if value is None else ("consistent" if value else "inconsistent")
