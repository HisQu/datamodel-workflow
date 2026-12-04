"""Spec (F158 part 3, Johannes, 3 Nov: "remove the failed example of 3/1482 from existance and
that that workflow run ever ran"): module D erases exactly the results a set of Runs recorded,
with their decisions and their graphs, and names what keeps them: a dataset version that holds
one (a release is published data). Another Run's results stay as they are."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.data import DatasetId, DatasetMetadata, ExtractionRecord, open_data_module
from dmw.data.knowledge.persistence.extractions_mongo import MongoExtractionRecords
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, ThreadId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.refs import ResultKey
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.curation_support import accepted_result, new_dataset, next_version
from tests.data.knowledge.test_lineages import _correction, _first

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.data import KnowledgeData

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

CURATOR: Final = UserId.generate()
PROJECT: Final = ProjectId.parse(fictional.PROJECT)
RUN: Final = ThreadId.parse(fictional.THREAD)
METADATA: Final = DatasetMetadata(
    title="Fictional register persons",
    description="Persons in an invented register.",
    licence="CC-BY-4.0",
    keywords=("fictional",),
)


@pytest_asyncio.fixture
async def knowledge(tmp_path: Path) -> AsyncIterator[KnowledgeData]:
    mapping_file = Path(__file__).parents[3] / "seed/rg/provenance-mapping.toml"
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=f"""
        [data.knowledge.project_provenance_mapping_files]
        "{fictional.PROJECT}" = "{mapping_file.as_posix()}"
        """,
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


async def test_a_runs_results_go_with_their_graphs_and_another_runs_stay(
    knowledge: KnowledgeData,
) -> None:
    own = ResultKey.parse(await accepted_result(knowledge, curator=CURATOR, output_entry=7))
    other_run = ThreadId.generate()
    others = await knowledge.extractions.record(
        fictional.agent_facts(output_entry=7).model_copy(update={"thread_id": str(other_run)})
    )
    iris = knowledge.iris

    listed = await knowledge.result_erasure.results_of_runs(PROJECT, [RUN])
    erased = await knowledge.result_erasure.erase(PROJECT, listed.results)
    again = await knowledge.result_erasure.erase(PROJECT, listed.results)

    assert listed.results == (str(own),)
    assert not listed.kept
    assert (erased, again) == (1, 0)
    assert await knowledge.records.extractions.find(own) is None
    gone = {iris.extraction(own), iris.provenance_graph(own)}
    assert await knowledge.store.missing_graphs(sorted(gone)) == gone
    kept = others.record.facts.key
    assert await knowledge.records.extractions.find(kept) is not None
    assert not await knowledge.store.missing_graphs([iris.extraction(kept)])


async def test_a_reader_holding_an_erased_result_never_writes_its_graphs_back(
    knowledge: KnowledgeData,
) -> None:
    """Sol delta S14: a reader that loaded a result's record before its erasure, and finds
    the graphs gone, rebuilds them only for results that still exist, so no graph naming the
    Run comes back."""
    own = ResultKey.parse(await accepted_result(knowledge, curator=CURATOR, output_entry=7))
    held_before = await knowledge.records.extractions.find_many([own])
    listed = await knowledge.result_erasure.results_of_runs(PROJECT, [RUN])
    await knowledge.result_erasure.erase(PROJECT, listed.results)

    await knowledge.extractions.ensure_in_store(held_before)

    iris = knowledge.iris
    gone = {iris.extraction(own), iris.provenance_graph(own)}
    assert await knowledge.store.missing_graphs(sorted(gone)) == gone


async def test_a_recording_that_resumes_after_its_result_was_erased_writes_no_graphs(
    knowledge: KnowledgeData, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol delta 2 S15: a recording whose insert committed, then waited (a retried POST),
    while the result's erasure ran, writes no graph for it when it resumes."""
    facts = fictional.agent_facts(output_entry=9)
    insert = MongoExtractionRecords.insert

    async def erased_meanwhile(records: MongoExtractionRecords, record: ExtractionRecord) -> bool:
        inserted = await insert(records, record)
        await knowledge.result_erasure.erase(PROJECT, [str(record.facts.key)])
        return inserted

    monkeypatch.setattr(MongoExtractionRecords, "insert", erased_meanwhile)

    await knowledge.extractions.record(facts)

    iris = knowledge.iris
    gone = {iris.extraction(facts.key), iris.provenance_graph(facts.key)}
    assert await knowledge.records.extractions.find(facts.key) is None
    assert await knowledge.store.missing_graphs(sorted(gone)) == gone


async def test_an_erasure_resumed_after_its_records_went_drops_their_graphs(
    knowledge: KnowledgeData,
) -> None:
    """Sol delta S14: the graphs' names come from the confirmed keys, so an erasure stopped
    after its records went drops their graphs on the next call."""
    own = ResultKey.parse(await accepted_result(knowledge, curator=CURATOR, output_entry=7))
    listed = await knowledge.result_erasure.results_of_runs(PROJECT, [RUN])
    await knowledge.records.extractions.delete([own])  # as a call stopped after its records

    erased = await knowledge.result_erasure.erase(PROJECT, listed.results)

    iris = knowledge.iris
    gone = {iris.extraction(own), iris.provenance_graph(own)}
    assert erased == 0
    assert await knowledge.store.missing_graphs(sorted(gone)) == gone


async def test_a_released_result_is_named_and_kept_by_its_version(
    knowledge: KnowledgeData,
) -> None:
    member = await accepted_result(knowledge, curator=CURATOR, output_entry=7)
    dataset = await new_dataset(knowledge, PROJECT, METADATA, CURATOR)
    await next_version(
        knowledge,
        DatasetId.parse(dataset.dataset_id),
        members=[ResultKey.parse(member)],
        expected_latest_version=0,
        actor=CURATOR,
    )

    listed = await knowledge.result_erasure.results_of_runs(PROJECT, [RUN])

    assert listed.kept
    assert listed.released == (f"{dataset.dataset_id}/1",)
    with pytest.raises(DmwError) as refused:  # its erasure checks again right before (Sol r1 S5)
        await knowledge.result_erasure.erase(PROJECT, listed.results)
    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert await knowledge.records.extractions.find(ResultKey.parse(member)) is not None


async def test_a_result_another_run_corrected_is_named_and_kept_with_its_lineage(
    knowledge: KnowledgeData,
) -> None:
    """The attack list's lineage case: a correction another Run made of this Run's result
    builds on it, so neither is erased, and the erasure itself refuses as well."""
    first = (await knowledge.extractions.record(_first())).record
    other_run = ThreadId.generate()
    correction = _correction(9, first.facts, "Ada, corrected", 5).model_copy(
        update={"thread_id": str(other_run)}
    )
    corrected = (await knowledge.extractions.record(correction)).record

    listed = await knowledge.result_erasure.results_of_runs(PROJECT, [RUN])

    assert listed.results == (str(first.facts.key),)
    assert listed.built_on == (str(corrected.facts.key),)
    with pytest.raises(DmwError) as refused:
        await knowledge.result_erasure.erase(PROJECT, listed.results)
    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    for kept in (first.facts.key, corrected.facts.key):
        assert await knowledge.records.extractions.find(kept) is not None
