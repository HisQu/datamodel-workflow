"""Spec: knowledge-data.md K-9b, "One project": a lineage holds one project's results. A base or
root another project recorded is never followed, shown or closed, also for a result stored
before the rule; new facts that name one are refused as a missing result. MongoDB; fictional
facts only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.data import (
    CarriedAnchor,
    CarriedForwardGeneration,
    CurationDecision,
    CurationDecisionId,
    CurationDecisionKind,
    CurationState,
    DatasetId,
    DatasetMetadata,
    ExtractionRecord,
    GraphDigests,
    evidence_spans,
    open_data_module,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId, ThreadId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.refs import SegmentRef, VersionRef
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.curation_support import new_dataset, next_version
from tests.data.knowledge.test_lineages import _correction, _first
from tests.support import at

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.data import DecidedExtraction, ExtractionFacts, KnowledgeData, ResultReference

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

CURATOR: Final = UserId.generate()
PROJECT: Final = ProjectId.parse(fictional.PROJECT)
ELSEWHERE: Final = ProjectId.generate()


@pytest_asyncio.fixture
async def knowledge(tmp_path: Path) -> AsyncIterator[KnowledgeData]:
    settings = mongo_test_settings(tmp_path)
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


def _elsewhere(facts: ExtractionFacts) -> ExtractionFacts:
    """The same facts as a Run of another project would have them."""
    return facts.model_copy(
        update={"project_id": str(ELSEWHERE), "thread_id": str(ThreadId.generate())}
    )


async def _stored(
    knowledge: KnowledgeData, facts: ExtractionFacts, accepted: datetime | None = None
) -> ExtractionFacts:
    """A result in the store as it stands, whatever recording or accepting it would say today:
    proposed, or `accepted` then."""
    acceptance = CurationDecision(
        decision_id=str(CurationDecisionId.generate()),
        extraction=str(facts.key),
        kind=CurationDecisionKind.ACCEPT,
        curator=str(CURATOR),
        comment="",
        at=accepted or facts.recorded_at,
    )
    digest = f"sha256:{'0' * 64}"
    record = ExtractionRecord(
        facts=facts,
        state=CurationState.PROPOSED if accepted is None else CurationState.ACCEPTED,
        digests=GraphDigests(
            mapping_version="fictional", assertion=digest, provenance=digest, quads=1
        ),
        recorded_at=facts.recorded_at,
        decisions=() if accepted is None else (acceptance,),
    )
    assert await knowledge.records.extractions.insert(record)
    return facts


async def _accept(knowledge: KnowledgeData, source: ResultReference) -> DecidedExtraction:
    return await knowledge.extractions.decide(
        source, kind=CurationDecisionKind.ACCEPT, comment="", curator=CURATOR
    )


async def _lineage(knowledge: KnowledgeData, facts: ExtractionFacts) -> list[str]:
    return [str(r.facts.key) for r in await knowledge.extractions.lineage(facts.key)]


async def test_a_decision_closes_and_compares_only_results_of_its_project(
    knowledge: KnowledgeData,
) -> None:
    first = _first()
    await knowledge.extractions.record(first)
    await _accept(knowledge, first.key)
    proposal = _correction(19, first, "Adelheid", minutes=3)
    await knowledge.extractions.record(proposal)
    other = await _stored(knowledge, _elsewhere(_correction(11, first, "Ada", minutes=1)))

    decided = await _accept(knowledge, other.key)

    assert (decided.record.state, decided.superseded) == (CurationState.ACCEPTED, ())
    assert (await knowledge.extractions.view(proposal.key)).state is CurationState.PROPOSED
    assert await _lineage(knowledge, proposal) == [str(first.key), str(proposal.key)]
    assert await _lineage(knowledge, other) == [str(other.key)]
    head = await knowledge.extractions.lineage_head(proposal.key)
    assert head is not None
    assert head.facts.key == first.key
    # The other project's later acceptance is no head this correction could be stale against.
    assert (await _accept(knowledge, proposal.key)).record.state is CurationState.ACCEPTED
    document = VersionRef.parse(fictional.DOCUMENT)
    for project, accepted in ((PROJECT, proposal), (ELSEWHERE, other)):
        heads = await knowledge.accepted_data.accepted_on_document(project, document)
        assert [head.facts.key for head in heads] == [accepted.key]


async def test_a_result_of_another_project_keeps_no_run(knowledge: KnowledgeData) -> None:
    first = _first()
    await knowledge.extractions.record(first)
    await _stored(knowledge, _elsewhere(_correction(15, first, "Ada", minutes=2)))

    run = ThreadId.parse(fictional.THREAD)
    kept = await knowledge.result_erasure.results_of_runs(PROJECT, [run])

    assert (kept.results, kept.built_on) == ((str(first.key),), ())


async def test_a_release_names_the_head_of_its_own_projects_lineage(
    knowledge: KnowledgeData,
) -> None:
    first = _first()
    await knowledge.extractions.record(first)
    await _accept(knowledge, first.key)
    head = _correction(11, first, "Adelheid", minutes=1)
    await knowledge.extractions.record(head)
    await _accept(knowledge, head.key)
    later = datetime.now(UTC) + timedelta(minutes=1)
    await _stored(knowledge, _elsewhere(_correction(15, first, "Ada", minutes=2)), later)

    dataset = await new_dataset(
        knowledge,
        PROJECT,
        DatasetMetadata(title="Fictional release", description="", licence="CC0", keywords=()),
        CURATOR,
    )
    with pytest.raises(DmwError) as refused:
        await next_version(
            knowledge,
            DatasetId.parse(dataset.dataset_id),
            members=[first.key, head.key],
            expected_latest_version=0,
            actor=CURATOR,
        )
    details = dict(refused.value.details)
    assert at(details, "problems", 0, "accepted_head") == str(head.key)


@pytest.mark.parametrize("named", ["base and root", "base", "root"])
async def test_new_facts_that_name_another_projects_result_are_refused(
    knowledge: KnowledgeData, named: str
) -> None:
    first = _first()
    await knowledge.extractions.record(first)
    crossing = _elsewhere(_correction(11, first, "Ada", minutes=1))
    assert crossing.instance_data is not None
    if named == "base":
        rootless = crossing.instance_data.model_copy(update={"entity_root": None})
        crossing = crossing.model_copy(update={"instance_data": rootless})
    elif named == "root":
        crossing = crossing.model_copy(update={"generation": first.generation})

    with pytest.raises(DmwError) as refused:
        await knowledge.extractions.record(crossing)

    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert refused.value.details["extraction"] == str(first.key)
    assert await knowledge.records.extractions.find(crossing.key) is None


async def test_a_result_stored_before_is_returned_again_but_not_carried_forward(
    knowledge: KnowledgeData,
) -> None:
    first = _first()
    await knowledge.extractions.record(first)
    stored = await _stored(knowledge, _elsewhere(_correction(11, first, "Ada", minutes=1)))

    assert not (await knowledge.extractions.record(stored)).created
    await _accept(knowledge, stored.key)
    with pytest.raises(DmwError) as refused:
        await knowledge.extractions.carry_forward(
            str(stored.key),
            {
                index: CarriedAnchor(SegmentRef.parse(span.segment), span.start, span.end)
                for index, span in enumerate(evidence_spans(stored))
            },
            CarriedForwardGeneration(
                revises=str(stored.key),
                change_set_id=str(ChangeSetId.generate()),
                impact="unchanged",
                curator=str(CURATOR),
                at=fictional.AT + timedelta(minutes=5),
                note="Fictional source unchanged.",
            ),
        )
    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert await _lineage(knowledge, stored) == [str(stored.key)]


async def test_a_root_recorded_later_by_another_project_stays_apart(
    knowledge: KnowledgeData,
) -> None:
    first = _first()
    earlier = _elsewhere(_correction(11, first, "Ada", minutes=1))
    await knowledge.extractions.record(earlier)

    await knowledge.extractions.record(first)

    assert await _lineage(knowledge, first) == [str(first.key)]
    assert await _lineage(knowledge, earlier) == [str(earlier.key)]
