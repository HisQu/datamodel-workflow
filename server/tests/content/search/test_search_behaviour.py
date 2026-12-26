"""What a search must find, by the behaviour cases in `search_behaviour_cases.toml`: the
meaning of the colleague who built v1's regest search (v1 app `e8c50237b`, MongoDBAPI
`feature/regest_search` `d5b1e248`), run on both engines through DMW's one search operation.

A case red on an engine passes while that engine still answers otherwise and fails once it
means the case, so the table is updated when an engine starts meaning it. (Not an xfail: the
gate requires every MongoDB test to pass.) Light mode skips the fuzzy cases: it
refuses fuzzy words (ADR-0034 D3), which `test_corpus_search.py` checks. All data is
fictional."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.content.public.corpus import SearchScoring
from dmw.kernel.errors import DmwError
from tests.content.search.corpus_search_support import LIGHT, make_corpus
from tests.content.search.search_behaviour import (
    behaviour_attached,
    behaviour_cases,
    behaviour_records,
    behaviour_segmentation,
)

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.corpus import CorpusSearchHit, CorpusSearchResult
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import CollectionVersionRef
    from tests.content.search.corpus_search_support import Recorded
    from tests.content.search.search_behaviour import BehaviourCase

pytestmark = [
    pytest.mark.asyncio(loop_scope="module"),
    pytest.mark.xdist_group("search_behaviour"),
]


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def behaviour_corpus(search_module: ContentModule) -> CollectionVersionRef:
    return await make_corpus(search_module, behaviour_records(), behaviour_segmentation())


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def behaviour_keys(
    search_module: ContentModule, behaviour_corpus: CollectionVersionRef
) -> dict[str, ItemId]:
    listed = await search_module.corpora.list_documents(behaviour_corpus, offset=0, limit=20)
    return {entry.key: entry.reference.item_id for entry in listed.documents}


@pytest.mark.parametrize("case", behaviour_cases(), ids=lambda case: case.case_id)
async def test_a_search_finds_what_the_case_says(
    search_module: ContentModule,
    behaviour_corpus: CollectionVersionRef,
    behaviour_keys: dict[str, ItemId],
    recorded: Recorded,
    case: BehaviourCase,
) -> None:
    engine = search_module.corpus_search.engine.engine.value
    if case.fuzzy and engine == LIGHT:
        pytest.skip("Light mode refuses fuzzy words (ADR-0034 D3).")
    recorded.data = behaviour_attached(behaviour_keys)
    try:

        async def page(offset: int, limit: int) -> CorpusSearchResult:
            return await search_module.corpus_search.search(
                [behaviour_corpus],
                case.query,
                segment_type=case.segment,
                limit=limit,
                offset=offset,
                unit_type=case.unit,
                attached=case.attached,
                scoring=None if case.scoring is SearchScoring.BM25 else case.scoring,
            )

        result = await page(0, 20)
        differences = _differences(case, result)
        # Sol r1, slice 3: the total doesn't depend on the page; page 2 of 1 is the second hit.
        first, second = await page(0, 1), await page(1, 1)
        if first.total != result.total:
            differences.append(f"total {first.total} on a page of 1, {result.total} on 20")
        if _found(second) != _found(result)[1:2]:
            differences.append(f"page 2 of 1 is {_found(second)}, not {_found(result)[1:2]}")
    except DmwError as error:
        differences = [] if case.refused else [f"refused: {error.message}"]
    else:
        if case.refused:
            differences.append("not refused")
    if engine in case.red:
        assert differences, f"{case.case_id} now holds on {engine}: take it out of `red`."
    else:
        assert not differences, f"{case.case_id}: {case.meaning} {differences}"


def _found(result: CorpusSearchResult) -> list[str]:
    return [_written(hit) for hit in result.hits]


def _written(hit: CorpusSearchHit) -> str:
    """A hit as the cases write it: its key, and its unit's path where it is one."""
    return hit.document_key if hit.unit is None else f"{hit.document_key}#{hit.unit.segment_path}"


def _differences(case: BehaviourCase, result: CorpusSearchResult) -> list[str]:
    """How the result differs from what the case says; empty when it holds."""
    keys = _found(result)
    differences = [] if result.cleared == case.cleared else [f"cleared: {result.cleared}"]
    if case.hits is not None and sorted(keys) != sorted(case.hits):
        differences.append(f"found {sorted(keys)}, not {sorted(case.hits)}")
    by_key = sorted(_written(hit) for hit in result.hits if hit.by_key)
    if by_key != sorted(case.by_key):
        differences.append(f"found by key {by_key}, not {sorted(case.by_key)}")
    if result.total != len(keys):  # every case's hits fit on its page
        differences.append(f"total {result.total}, not {len(keys)}")
    if case.first is not None and keys[:1] != [case.first]:
        differences.append(f"first {keys[:1]}, not {case.first}")
    if case.equal_scores and len({hit.score for hit in result.hits}) != 1:
        differences.append(f"scores {[hit.score for hit in result.hits]}, not all equal")
    return differences
