"""The evaluator's own rules: v1's abbreviation expansion and the similar-entry choice."""

from __future__ import annotations

from dmw_slice_eval.gold import EntryText, GoldEntry
from dmw_slice_eval.harness import Case, expand, similar


def test_expansion_follows_v1s_rule() -> None:
    table = [("rem. plen.", "remissio plenaria"), ("dioc.", "diocesis")]
    assert expand("Nemo dioc. rem. plen. 1425", table) == "Nemo diocesis remissio plenaria 1425"


def test_similar_entries_are_the_most_overlapping_others() -> None:
    def case(name: str, terms: set[str]) -> Case:
        gold = GoldEntry(entry=name, subentry="1", classes=tuple(terms), properties=())
        return Case(
            gold=gold, text=EntryText("", ""), classes=frozenset(terms), properties=frozenset()
        )

    cases = [case("a", {"x"}), case("b", {"x", "y"}), case("c", {"z"}), case("d", {"q"})]
    anchors = [frozenset({"x"}), frozenset({"x", "y"}), frozenset({"z"}), frozenset({"q"})]
    chosen = similar(cases, 0, anchors)
    assert next(e.reference for e in chosen) == "gold:b"
