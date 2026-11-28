"""Where a search's next page starts (#218; Sol r1 F5): "Show more" never asks beyond what a
search may list (`content.maximum_listed_items`), and stops once every hit is listed."""

from __future__ import annotations

from dmw.content.services.corpus.corpus_search_request import SearchPage


def test_the_next_page_starts_after_the_hits_listed() -> None:
    assert SearchPage(offset=20, limit=20, reach=500).next_offset(20, total=41) == 40


def test_no_next_page_once_every_hit_is_listed() -> None:
    assert SearchPage(offset=20, limit=20, reach=500).next_offset(21, total=41) is None
    assert SearchPage(offset=0, limit=20, reach=500).next_offset(0, total=0) is None


def test_no_next_page_beyond_the_reach_though_more_hits_match() -> None:
    """501 hits and a reach of 500: the last page ends at 500, and none follows it."""
    assert SearchPage(offset=480, limit=20, reach=500).next_offset(20, total=501) is None
