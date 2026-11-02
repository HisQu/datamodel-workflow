"""The corpus search tests' fixtures (`corpus_search_support.py`): one content module per test
module and engine, the results module D records, and the fictional register."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from tests.content.conftest import settings_for
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.content.search.corpus_search_support import (
    LIGHT,
    MONGODB_SEARCH,
    Recorded,
    SearchModule,
    make_corpus,
    require_mongot,
)
from tests.support import clear_dmw_environment

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.content import ContentModule
    from dmw.kernel.refs import CollectionVersionRef


@pytest_asyncio.fixture(
    scope="module",
    loop_scope="module",
    params=[
        LIGHT,
        pytest.param(MONGODB_SEARCH, marks=pytest.mark.mongo_integration),
    ],
)
async def search_module(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory, recorded: Recorded
) -> AsyncIterator[ContentModule]:
    tmp_path = tmp_path_factory.mktemp("corpus-search")
    with pytest.MonkeyPatch.context() as patch:
        clear_dmw_environment(patch)
        settings = (
            settings_for(tmp_path) if request.param == LIGHT else mongo_test_settings(tmp_path)
        )
    if request.param == LIGHT:
        async with SearchModule(settings, connection=None, recorded=recorded) as module:
            yield module
        return
    async with mongo_test_connection(settings) as connection:
        await require_mongot(connection)
        async with SearchModule(settings, connection=connection, recorded=recorded) as module:
            yield module


@pytest.fixture(scope="module")
def recorded() -> Recorded:
    return Recorded()


@pytest.fixture(autouse=True)
def isolated_attached_data(recorded: Recorded) -> None:
    """Each test starts with no recorded results."""
    recorded.data = []


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def register(search_module: ContentModule) -> CollectionVersionRef:
    return await make_corpus(search_module, REGISTER_RECORDS, REGISTER_SEGMENTATION)
