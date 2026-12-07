"""Vita assembly (workflows.md W-14), knowledge data's one rule: assembly merges identical
statements, keeps all their evidence and the strongest claim, and stays partial while a part
is missing; a part gives the statements with words in its vita. Fictional vitae only."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.data import RecordedEvidence, RecordedStatement, VitaPart, assemble_vita, vita_statements
from dmw.kernel.checks import ClaimKind

DOCUMENT: Final = "0192f0c1-0000-7000-8000-000000000001@" + "a" * 40
OTHER: Final = "0192f0c1-0000-7000-8000-000000000002@" + "a" * 40


def _statement(
    triple: str, quote: str, start: int, note: str = "", *, document: str = DOCUMENT
) -> RecordedStatement:
    return RecordedStatement(
        triples=(triple,),
        evidence=(
            RecordedEvidence(segment=f"{document}#head", start=start, end=start + 3, quote=quote),
        ),
        note=note,
    )


def test_assembly_merges_identical_statements_keeps_every_evidence_and_the_origin() -> None:
    ada = "<urn:dmw:entity:ada> <http://x/p> <http://x/q> ."
    bob = "<urn:dmw:entity:bob> <http://x/p> <http://x/q> ."
    first = VitaPart("u1", "t#5", (_statement(ada, "Ada", 0), _statement(bob, "Bob", 10)))
    second = VitaPart("u2", "t#9", (_statement(ada, "Ada", 40, note="again"),))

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
    parts = [VitaPart("u1", "t#5", (first,)), VitaPart("u2", "t#9", (second,))]

    assembled = assemble_vita("v", ["u1", "u2"], parts)

    assert [statement.claim for statement in assembled.statements] == [merged]
    explicit = assemble_vita(
        "v",
        ["u1", "u2"],
        [
            VitaPart(part.unit, part.output, (_statement(ada, "Ada", start),))
            for part, start in zip(parts, (0, 40), strict=True)
        ],
    )
    assert (explicit.digest == assembled.digest) is (merged is ClaimKind.EXPLICIT)


def test_a_vita_stays_partial_until_every_required_part_has_an_output() -> None:
    only = VitaPart(
        "u1", "t#5", (_statement("<urn:dmw:entity:a> <http://x/p> <http://x/q> .", "A", 0),)
    )

    partial = assemble_vita("v", ["u1", "u2"], [only])

    assert not partial.complete
    assert partial.missing_units == ("u2",)


def test_a_part_gives_its_vita_only_the_statements_with_words_in_it() -> None:
    here = _statement("<urn:dmw:entity:a> <http://x/p> <http://x/q> .", "A", 0)
    elsewhere = _statement("<urn:dmw:entity:b> <http://x/p> <http://x/q> .", "B", 0, document=OTHER)

    assert vita_statements(DOCUMENT, [here, elsewhere]) == (here,)
