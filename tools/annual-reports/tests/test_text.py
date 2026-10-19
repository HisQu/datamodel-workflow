"""Normalisation and line joining: the rules that decide the stored text."""

from __future__ import annotations

import pytest

from dmw_ar.layout.text import ends_sentence, join_lines, line_text, matching_key, normalise


def test_normalisation_writes_out_ligatures_and_spaces_and_drops_soft_hyphens() -> None:
    assert normalise("ﬁnanziell") == "finanziell"
    assert normalise("Eﬀekt") == "Effekt"
    assert normalise("1 234 Mio. €") == "1 234 Mio. €"
    assert normalise("Konzern­steuerung") == "Konzernsteuerung"
    assert normalise("–1.234 (12) 1.234,5") == "–1.234 (12) 1.234,5"


@pytest.mark.parametrize(
    ("previous", "following", "joined", "dehyphenated"),
    [
        ("Das Unterneh-", "mensziel ist", "Das Unternehmensziel ist", True),
        (
            "Die Forschungs-",
            "und Entwicklungskosten",
            "Die Forschungs- und Entwicklungskosten",
            False,
        ),
        ("die Festnetz-", "Anschlüsse", "die Festnetz-Anschlüsse", False),
        ("ohne Trennung", "weiter", "ohne Trennung weiter", False),
        ("weiche Tren­", "nung", "weiche Trennung", True),
    ],
)
def test_lines_join_with_hyphenation_rules(
    previous: str, following: str, joined: str, *, dehyphenated: bool
) -> None:
    result = join_lines(previous, following)
    assert (result.text, result.dehyphenated) == (joined, dehyphenated)
    assert result.text[result.following_start :].endswith(following)


def test_a_soft_hyphen_ending_a_line_survives_until_joining() -> None:
    assert line_text("Konzern­steu­") == "Konzernsteu­"


def test_sentence_ends_and_matching_keys() -> None:
    assert ends_sentence("Das ist alles.“")
    assert not ends_sentence("und die")
    assert matching_key("Zusammen­gefasster Lagebericht 38") == ("zusammengefassterlagebericht38")
