"""A corpus's key forms (D-6, CO-14): a short form and the key it stands for."""

from __future__ import annotations

import pytest

from dmw.content.public.corpus import KeyForm


def test_a_short_form_parts_its_numbers_so_a_key_splits_one_way() -> None:
    """Sol S4: adjacent numbers would let a written key split many ways, and matching slow."""
    for short in ("{a}{b}", "{a} {b}", "{a}1{b}"):
        with pytest.raises(ValueError, match="parts its numbers"):
            KeyForm(short=short, key="{a:1}{b:1}")
    four = KeyForm(short="{a}/{b}/{c}/{d}", key="{a:1}{b:1}{c:1}{d:1}")
    assert four.key_of("1" * 45 + "x") is None
    assert four.key_of("1/2/3/4") == "1234"
