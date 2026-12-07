"""Where a search's next page starts (#218; Sol r1 F5): "Show more" never asks beyond what a
search may list (`content.maximum_listed_items`), and stops once every hit is listed."""

from __future__ import annotations

import pytest

from dmw.content.services.corpus.corpus_search_request import SearchPage


@pytest.mark.parametrize(
    ("page", "listed", "total", "next_offset"),
    [
        (SearchPage(offset=20, limit=20, reach=500), 20, 41, 40),
        (SearchPage(offset=20, limit=20, reach=500), 21, 41, None),
        (SearchPage(offset=0, limit=20, reach=500), 0, 0, None),
        # 501 hits and a reach of 500: the last page ends at 500, and none follows it.
        (SearchPage(offset=480, limit=20, reach=500), 20, 501, None),
    ],
    ids=["after the hits listed", "every hit listed", "no hits", "beyond the reach"],
)
def test_no_next_page_beyond_the_reach_though_more_hits_match(
    page: SearchPage, listed: int, total: int, next_offset: int | None
) -> None:
    assert page.next_offset(listed, total=total) == next_offset
