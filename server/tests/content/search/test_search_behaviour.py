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

from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.content.search.corpus_search_support import LIGHT, make_corpus
from tests.content.search.search_behaviour import behaviour_cases, behaviour_records

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.corpus import CorpusSearchResult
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
) -> None:
    engine = search_module.corpus_search.engine.engine.value
    if case.fuzzy and engine == LIGHT:
        pytest.skip("Light mode refuses fuzzy words (ADR-0034 D3).")
    # The search API takes no scoring choice yet: a `constant` case runs with BM25 and fails
    # on its scores. Once it does, pass `case.scoring` here and the case turns green.
    result = await search_module.corpus_search.search(
        [behaviour_corpus], case.query, segment_type=None, limit=20
    )

    differences = _differences(case, result)
    if engine in case.red:
        assert differences, f"{case.case_id} now holds on {engine}: take it out of `red`."
    else:
        assert not differences, f"{case.case_id}: {case.meaning} {differences}"


def _differences(case: BehaviourCase, result: CorpusSearchResult) -> list[str]:
    """How the result differs from what the case says; empty when it holds."""
    keys = [hit.document_key for hit in result.hits]
    differences = []
    if case.hits is not None and sorted(keys) != sorted(case.hits):
        differences.append(f"found {sorted(keys)}, not {sorted(case.hits)}")
    if case.first is not None and keys[:1] != [case.first]:
        differences.append(f"first {keys[:1]}, not {case.first}")
    if case.equal_scores and len({hit.score for hit in result.hits}) != 1:
        differences.append(f"scores {[hit.score for hit in result.hits]}, not all equal")
    return differences
