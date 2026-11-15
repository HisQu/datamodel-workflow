"""The search copy's MongoDB Search index serves both paths of v1's mapping (`convert_query.py`
at MongoDBAPI `d5b1e248`): a bare word as `text` on a field matches the starts of words, and
`phrase` on the field's `exact` form matches whole words, for all segments and for one
segment type. The operators are written here as his mapping writes them, so the index is
ready before DMW calls his mapping. All data is fictional (`search_behaviour_cases.toml`)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.search.mongo_corpus_search import DOCUMENTS_COLLECTION
from dmw.content.search.mongo_query import (
    EXACT,
    SEARCH_INDEX_DEFINITION,
    SEARCH_INDEX_NAME,
    text_path,
)
from dmw.kernel.persistence.documents import SearchIndexDefinition
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.content.search.corpus_search_support import (
    Recorded,
    SearchModule,
    make_corpus,
    require_mongot,
)
from tests.content.search.search_behaviour import behaviour_records
from tests.support import clear_dmw_environment

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.persistence.documents import Document

pytestmark = [pytest.mark.asyncio, pytest.mark.mongo_integration]


async def test_the_index_matches_word_starts_and_exact_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clear_dmw_environment(monkeypatch)
    settings = mongo_test_settings(tmp_path)
    async with mongo_test_connection(settings) as connection:
        await require_mongot(connection)
        async with SearchModule(settings, connection=connection, recorded=Recorded()) as module:
            version = await make_corpus(module, behaviour_records(), REGISTER_SEGMENTATION)
            await module.corpus_search.search([version], "cleric", segment_type=None, limit=1)
            documents = connection.document_collection(DOCUMENTS_COLLECTION)

            async def keys(operator: Document) -> list[str]:
                within: Document = {"in": {"path": "version_keys", "value": [str(version)]}}
                found = await documents.search(
                    SEARCH_INDEX_NAME,
                    {"compound": {"must": [operator], "filter": [within]}},
                    limit=20,
                    fields=("document_key",),
                )
                return sorted(str(record["document_key"]) for record in found)

            for segment_type, word_starts, whole_word in (
                (None, ["b/1", "b/2", "b/4"], ["b/2", "b/4"]),
                ("head", ["b/1", "b/2", "b/4"], ["b/2", "b/4"]),
                ("subentry", [], []),
            ):
                path = text_path(segment_type)
                exact = {"value": path, "multi": EXACT}
                assert await keys({"text": {"query": "FRÍED", "path": path}}) == word_starts
                assert await keys({"phrase": {"query": "fried", "path": exact, "slop": 0}}) == (
                    whole_word
                )
            # A word start is a start: `fried` is inside Gotfried (b/3) and doesn't find it,
            # and a phrase's words are whole on the exact form.
            assert await keys({"text": {"query": "otfried", "path": "segments"}}) == []
            assert (
                await keys(
                    {"phrase": {"query": "in Sonst", "path": {"value": "segments", "multi": EXACT}}}
                )
                == []
            )


_EARLIER_DEFINITION: Final[Document] = {
    "analyzer": "lucene.standard",
    "mappings": {"dynamic": False, "fields": {"segments": {"type": "string"}}},
}
"""An index as an earlier release left it: no `exact` form, no segment types."""


async def test_a_changed_index_is_searched_only_once_it_serves_the_new_definition(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A deployed server keeps its search index; the first search after an upgrade replaces
    its definition and waits until `mongot` serves the new one, never querying the old."""
    clear_dmw_environment(monkeypatch)
    settings = mongo_test_settings(tmp_path)
    async with mongo_test_connection(settings) as connection:
        await require_mongot(connection)
        documents = connection.document_collection(DOCUMENTS_COLLECTION)
        earlier = SearchIndexDefinition(name=SEARCH_INDEX_NAME, definition=_EARLIER_DEFINITION)
        await documents.ensure_search_index(earlier)
        current = SearchIndexDefinition(name=SEARCH_INDEX_NAME, definition=SEARCH_INDEX_DEFINITION)
        async with SearchModule(settings, connection=connection, recorded=Recorded()) as module:
            version = await make_corpus(module, behaviour_records(), REGISTER_SEGMENTATION)

            result = await module.corpus_search.search(
                [version], '"benefice in Sonstwo" confrmed~1', segment_type="subentry", limit=5
            )

            assert [hit.document_key for hit in result.hits] == ["b/3"]
            assert await documents.search_index_serves(current)
