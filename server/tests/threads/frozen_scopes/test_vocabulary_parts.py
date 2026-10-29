"""Spec: TR-B1b-01, Sol r1 S1 and r2 S2: a reference vocabulary larger than a source unit
goes as ordered parts, each at most `UNIT_BYTES` and fitting a text page as JSON, cut at a
line end where one falls within the bound, which join back to its Turtle; a part never
splits a character."""

from __future__ import annotations

import pytest

from dmw.kernel.digests import sha256_digest
from dmw.kernel.errors import DmwError
from dmw.threads.frozen_scopes.models import UNIT_BYTES
from dmw.threads.frozen_scopes.vocabulary_parts import part_of, part_unit, vocabulary_parts

REFERENCE = "01a1838a-0000-7000-8000-00000000aaaa@" + "a" * 40
_LINE = '<urn:fictional:Schreiber> rdfs:label "Schreiber à Köln"@de .\n'


@pytest.mark.parametrize(
    "turtle",
    [
        "",
        _LINE,
        _LINE * (2 * UNIT_BYTES // len(_LINE.encode())),
        "# " + "ö" * UNIT_BYTES + "\n" + _LINE,
        # Sol r2's witness: one unit of raw bytes whose JSON fills a text page to the byte.
        "#" + "\u0001" * 629_098 + "a" * 419_476 + "\n",
    ],
    ids=["empty", "one line", "many lines", "one line longer than a unit", "control characters"],
)
def test_parts_fit_a_unit_and_a_page_and_join_back_to_the_turtle(turtle: str) -> None:
    parts = vocabulary_parts(REFERENCE, turtle)

    assert "".join(part.text for part in parts) == turtle
    assert [part.unit for part in parts] == [part_unit(REFERENCE, i) for i in range(len(parts))]
    for part in parts:
        assert len(part.text.encode("utf-8")) <= UNIT_BYTES
        assert part.fits_a_page()
        assert part.text_sha256 == sha256_digest(part.text.encode("utf-8"))


def test_parts_end_at_a_line_end_where_one_falls_within_the_bound() -> None:
    parts = vocabulary_parts(REFERENCE, _LINE * (2 * UNIT_BYTES // len(_LINE.encode())))

    assert len(parts) > 1
    assert all(part.text.endswith("\n") for part in parts)


def test_a_part_unit_names_its_artifact_version_and_index_in_order() -> None:
    units = [part_unit(REFERENCE, index) for index in range(12)]

    assert units == sorted(units)
    assert [part_of(unit) for unit in units] == [(REFERENCE, index) for index in range(12)]
    with pytest.raises(DmwError):
        part_of(REFERENCE)
