"""Spec: the `accepted_instance_data` selector's answer (K-9, F11) holds every accepted head
of the project, not one page of the listing: `maximum_listed_extractions` bounds what a request
lists, not what a tool reads. It comes statement by statement, each read again by its
reference, and together the statements are the accepted graph, however many a result has.
MongoDB; fictional facts only."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.data import (
    CurationDecisionKind,
    InstanceDataFacts,
    RecordedEvidence,
    RecordedStatement,
    open_data_module,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.rdf import canonical_n_triples
from dmw.kernel.refs import VersionRef
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.test_lineages import ADA, _first

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.data import KnowledgeData

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

UNIT_BYTES: Final = 1024 * 1024
"""A frozen unit's bound (`frozen_scopes/models.py`)."""


@pytest_asyncio.fixture
async def knowledge(tmp_path: Path) -> AsyncIterator[KnowledgeData]:
    settings = mongo_test_settings(
        tmp_path,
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
        release_test_database(settings)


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


async def test_each_statement_is_its_own_unit_and_together_they_are_the_graph(
    knowledge: KnowledgeData,
) -> None:
    """One result far beyond a hundred statements: each statement is a unit far under a
    unit's bound, given again by its reference, and their union is the result's assertion
    graph, of the project and of its document."""
    statements = tuple(
        RecordedStatement(
            triples=(f'{ADA}"Ada {number}" .',),
            evidence=(
                RecordedEvidence(
                    segment=f"{fictional.DOCUMENT}#entry.1", start=0, end=3, quote="Ada"
                ),
            ),
            note=f"Fictional statement {number}.",
        )
        for number in range(1, 251)
    )
    facts = _first().model_copy(
        update={
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION, entity_root=None, statements=statements
            )
        }
    )
    record = (await knowledge.extractions.record(facts)).record
    await knowledge.extractions.decide(
        facts.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=UserId.generate()
    )
    graph = canonical_n_triples(knowledge.extractions.graphs(record).assertion).decode()
    project = ProjectId.parse(fictional.PROJECT)
    document = VersionRef.parse(fictional.DOCUMENT)

    for on in (None, document):
        read = await knowledge.extractions.accepted_instance_data(project, on)

        assert len(read.statements) == 250
        assert read.n_triples == graph
        for statement in read.statements:
            assert len(statement.n_triples.encode()) < UNIT_BYTES
            again = await knowledge.extractions.accepted_statement(statement.reference, on)
            assert again == statement.n_triples
    elsewhere = VersionRef.parse(f"{document.item_id}@{'9' * 40}")
    with pytest.raises(DmwError) as refused:
        await knowledge.extractions.accepted_statement(read.statements[0].reference, elsewhere)
    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND, "said on another version only"
