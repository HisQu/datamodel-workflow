"""Spec: TR-B1b-01, Sol r1 S1: a reference vocabulary larger than a source unit goes as
ordered parts of at most `UNIT_BYTES` each, cut at a line end where one falls within the
bound, which join back to its Turtle; a part never splits a character."""

from __future__ import annotations

import pytest

from dmw.kernel.errors import DmwError
from dmw.threads.frozen_scopes.models import UNIT_BYTES
from dmw.threads.frozen_scopes.vocabulary_parts import part_of, part_unit, turtle_parts

_LINE = '<urn:fictional:Schreiber> rdfs:label "Schreiber à Köln"@de .\n'


@pytest.mark.parametrize(
    "turtle",
    [
        "",
        _LINE,
        _LINE * (2 * UNIT_BYTES // len(_LINE.encode())),
        "# " + "ö" * UNIT_BYTES + "\n" + _LINE,
    ],
    ids=["empty", "one line", "many lines", "one line longer than a unit"],
)
def test_parts_stay_within_a_unit_and_join_back_to_the_turtle(turtle: str) -> None:
    parts = turtle_parts(turtle)

    assert "".join(parts) == turtle
    assert all(len(part.encode("utf-8")) <= UNIT_BYTES for part in parts)


def test_parts_end_at_a_line_end_where_one_falls_within_the_bound() -> None:
    parts = turtle_parts(_LINE * (2 * UNIT_BYTES // len(_LINE.encode())))

    assert len(parts) > 1
    assert all(part.endswith("\n") for part in parts)


def test_a_part_unit_names_its_artifact_version_and_index_in_order() -> None:
    reference = "01a1838a-0000-7000-8000-00000000aaaa@" + "a" * 40
    units = [part_unit(reference, index) for index in range(12)]

    assert units == sorted(units)
    assert [part_of(unit) for unit in units] == [(reference, index) for index in range(12)]
    with pytest.raises(DmwError):
        part_of(reference)
