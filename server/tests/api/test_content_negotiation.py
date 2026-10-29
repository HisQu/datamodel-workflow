"""Choosing a representation by media range and q-value (RFC 9110 §12.5.1)."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.api.content_negotiation import preferred, preferred_language

OFFERED: Final = ("application/json", "application/n-quads", "application/trig")


@pytest.mark.parametrize(
    ("accept", "chosen"),
    [
        ("application/n-quads;q=0, application/trig;q=1", "application/trig"),
        ("application/trig;q=0.1, application/n-quads;q=0.9", "application/n-quads"),
        ("application/n-quads", "application/n-quads"),
        ("Application/TriG", "application/trig"),
        ("application/*;q=0.5, application/trig", "application/trig"),
        ("application/*;q=0, application/trig", "application/trig"),
        ("*/*", "application/json"),
        ("", "application/json"),
        ("application/json;q=0.2, */*;q=0.1", "application/json"),
        ("application/json;q=0, application/n-quads;q=0.3, */*", "application/trig"),
    ],
)
def test_the_highest_quality_wins_and_json_wins_ties(accept: str, chosen: str) -> None:
    assert preferred(accept, OFFERED) == chosen


@pytest.mark.parametrize(
    "accept",
    ["application/n-quads;q=0", "image/png", "*/*;q=0", "application/trig;q=nonsense"],
)
def test_q_zero_excludes_and_nothing_acceptable_is_none(accept: str) -> None:
    assert preferred(accept, OFFERED) is None


def test_the_language_asked_for_first_is_the_one_of_highest_quality() -> None:
    """P-21: content reads give names in the person's language, from `Accept-Language`."""
    assert preferred_language("de-DE,de;q=0.9,en;q=0.5") == "de-de"
    assert preferred_language("en;q=0.4, de;q=0.8") == "de"
    assert preferred_language("*") is None
    assert preferred_language("de;q=0") is None
    assert preferred_language(None) is None
