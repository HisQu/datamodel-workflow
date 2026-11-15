"""What a search must find, by the behaviour cases in `search_behaviour_cases.toml`: the
meaning of the colleague who built v1's regest search (v1 app `e8c50237b`, MongoDBAPI
`feature/regest_search` `d5b1e248`), run on both engines through DMW's one search operation.

A case red on an engine is expected to fail there and fails the run once it passes, so the
table is updated when an engine starts meaning it. Light mode skips the fuzzy cases: it
refuses fuzzy words (ADR-0034 D3), which `test_corpus_search.py` checks. All data is
fictional."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.content.search.corpus_search_support import LIGHT, make_corpus
from tests.content.search.search_behaviour import behaviour_cases, behaviour_records

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.refs import CollectionVersionRef
    from tests.content.search.search_behaviour import BehaviourCase

pytestmark = [
    pytest.mark.asyncio(loop_scope="module"),
    pytest.mark.xdist_group("search_behaviour"),
]


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def behaviour_corpus(search_module: ContentModule) -> CollectionVersionRef:
    return await make_corpus(search_module, behaviour_records(), REGISTER_SEGMENTATION)


@pytest.mark.parametrize("case", behaviour_cases(), ids=lambda case: case.case_id)
async def test_a_search_finds_what_the_case_says(
    search_module: ContentModule,
    behaviour_corpus: CollectionVersionRef,
    case: BehaviourCase,
    request: pytest.FixtureRequest,
) -> None:
    engine = search_module.corpus_search.engine.engine.value
    if case.fuzzy and engine == LIGHT:
        pytest.skip("Light mode refuses fuzzy words (ADR-0034 D3).")
    if engine in case.red:
        request.applymarker(pytest.mark.xfail(strict=True, reason=case.red_because))
    # The search API takes no scoring choice yet: a `constant` case runs with BM25 and fails
    # on its scores. Once it does, pass `case.scoring` here and the case turns green.
    result = await search_module.corpus_search.search(
        [behaviour_corpus], case.query, segment_type=None, limit=20
    )

    keys = [hit.document_key for hit in result.hits]
    if case.hits is not None:
        assert sorted(keys) == sorted(case.hits), case.meaning
    if case.first is not None:
        assert keys[:1] == [case.first], case.meaning
    if case.equal_scores:
        assert len({hit.score for hit in result.hits}) == 1, case.meaning
