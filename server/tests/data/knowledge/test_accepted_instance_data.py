"""Spec: the `accepted_instance_data@1` selector's answer (K-9, F11) holds every accepted head
of the project, not one page of the listing: `maximum_listed_extractions` bounds what a request
lists, not what a tool reads. MongoDB; fictional facts only."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.data import CurationDecisionKind, open_data_module
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.content.mongo_support import (
    KNOWLEDGE_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.test_lineages import _first

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.data import KnowledgeData

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest_asyncio.fixture
async def knowledge(tmp_path: Path) -> AsyncIterator[KnowledgeData]:
    settings = mongo_test_settings(
        tmp_path,
        database_prefix=KNOWLEDGE_TEST_DATABASE_PREFIX,
        extra_configuration="[data.knowledge]\nmaximum_listed_extractions = 1\n",
    )
    try:
        async with (
            open_mongo_database_connection(settings.mongo) as connection,
            open_data_module(
                settings.data, connection, now=lambda: datetime.now(UTC), store_directory=None
            ) as data,
        ):
            await data.knowledge.recover()
            yield data.knowledge
    finally:
        drop_test_database(settings)


async def test_every_accepted_head_is_read_beyond_the_listing_limit(
    knowledge: KnowledgeData,
) -> None:
    curator = UserId.generate()
    sources = []
    for entry in (7, 21):
        # Two independent lineages: each result is its own accepted head.
        facts = _first().model_copy(update={"output_entry": entry})
        await knowledge.extractions.record(facts)
        await knowledge.extractions.decide(
            facts.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=curator
        )
        sources.append(str(facts.key))

    answer = await knowledge.extractions.accepted_instance_data(ProjectId.parse(fictional.PROJECT))

    assert sorted(answer.results) == sorted(sources)
