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
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.content.search.corpus_search_support import LIGHT, make_corpus
from tests.content.search.search_behaviour import (
    behaviour_attached,
    behaviour_cases,
    behaviour_records,
)

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.corpus import CorpusSearchResult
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
    return await make_corpus(search_module, behaviour_records(), REGISTER_SEGMENTATION)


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
        result = await search_module.corpus_search.search(
            [behaviour_corpus],
            case.query,
            segment_type=None,
            limit=20,
            scoring=None if case.scoring is SearchScoring.BM25 else case.scoring,
        )
        differences = _differences(case, result)
        # Sol r1, slice 3: the total doesn't depend on the page.
        first = await search_module.corpus_search.search(
            [behaviour_corpus],
            case.query,
            segment_type=None,
            limit=1,
            scoring=None if case.scoring is SearchScoring.BM25 else case.scoring,
        )
        if first.total != result.total:
            differences.append(f"total {first.total} on a page of 1, {result.total} on 20")
    except DmwError as error:
        differences = [] if case.refused else [f"refused: {error.message}"]
    else:
        if case.refused:
            differences.append("not refused")
    if engine in case.red:
        assert differences, f"{case.case_id} now holds on {engine}: take it out of `red`."
    else:
        assert not differences, f"{case.case_id}: {case.meaning} {differences}"


def _differences(case: BehaviourCase, result: CorpusSearchResult) -> list[str]:
    """How the result differs from what the case says; empty when it holds."""
    keys = [hit.document_key for hit in result.hits]
    differences = [] if result.cleared == case.cleared else [f"cleared: {result.cleared}"]
    if case.hits is not None and sorted(keys) != sorted(case.hits):
        differences.append(f"found {sorted(keys)}, not {sorted(case.hits)}")
    if result.total != len(keys):  # every case's hits fit on its page
        differences.append(f"total {result.total}, not {len(keys)}")
    if case.first is not None and keys[:1] != [case.first]:
        differences.append(f"first {keys[:1]}, not {case.first}")
    if case.equal_scores and len({hit.score for hit in result.hits}) != 1:
        differences.append(f"scores {[hit.score for hit in result.hits]}, not all equal")
    return differences
