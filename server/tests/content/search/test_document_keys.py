"""A corpus's key forms (D-6, CO-14): a short form and the key it stands for."""

from __future__ import annotations

import pytest

from dmw.content.domain.document_keys import short_key
from dmw.content.public.corpus import KeyForm


def test_a_short_form_parts_its_numbers_so_a_key_splits_one_way() -> None:
    """Sol S4: adjacent numbers would let a written key split many ways, and matching slow."""
    for short in ("{a}{b}", "{a} {b}", "{a}1{b}"):
        with pytest.raises(ValueError, match="parts its numbers"):
            KeyForm(short=short, key="{a:1}{b:1}")
    four = KeyForm(short="{a}/{b}/{c}/{d}", key="{a:1}{b:1}{c:1}{d:1}")
    assert four.key_of("1" * 45 + "x") is None
    assert four.key_of("1/2/3/4") == "1234"


def test_a_key_is_written_in_the_first_short_form_that_writes_it() -> None:
    """F136 (Johannes, 2 Nov: v1 showed "3/134" for 10300134): a corpus's key forms also write its
    keys short, the inverse of reading them, so any corpus shows them in its declared form; the
    first form that writes a key is its short form, and a key no form writes has none."""
    register = KeyForm(short="{volume}/{entry}", key="1{volume:2}{entry:5}")
    assert register.short_of("10300134") == "3/134"
    assert register.short_of("11000058") == "10/58"
    for not_written in ("1030013", "103001345", "20300134", "1030O134", "Letter 1"):
        assert register.short_of(not_written) is None
    for key in ("10100001", "10999999", "10300058", "10000000"):
        short = register.short_of(key)
        assert short is not None
        assert register.key_of(short) == key
    spelled = KeyForm(short="RG {volume}, no. {entry}", key="1{volume:2}{entry:5}")
    assert short_key("10300134", (register, spelled)) == "3/134"
    assert short_key("10300134", (spelled, register)) == "RG 3, no. 134"
    assert short_key("Letter 1", (register, spelled)) is None
    assert short_key("10300134", ()) is None
