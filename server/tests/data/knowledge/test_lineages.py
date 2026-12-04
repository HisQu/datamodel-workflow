"""K-9b: merge any proposal against the accepted head and close included/newer proposals.
MongoDB; fictional facts only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.data import (
    BulkDecisionRefusal,
    BulkMark,
    CarriedAnchor,
    CarriedForwardGeneration,
    CurationDecision,
    CurationDecisionKind,
    CurationState,
    DatasetId,
    DatasetMetadata,
    ExtractionFacts,
    HumanGeneration,
    InstanceDataFacts,
    PackageFormat,
    RecordedEvidence,
    RecordedStatement,
    evidence_spans,
    open_data_module,
)
from dmw.data.knowledge.persistence.extractions_mongo import MongoExtractionRecords
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.refs import SegmentRef
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.curation_support import new_dataset, next_version

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.data import ExtractionRecord, KnowledgeData

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

CURATOR: Final = UserId.generate()
ADA: Final = "<urn:dmw:entity:ada> <http://example.invalid/fictional#name> "


def _instance(name: str, *, entity_root: str | None) -> InstanceDataFacts:
    return InstanceDataFacts(
        model=fictional.CONTENT_VERSION,
        entity_root=entity_root,
        statements=(
            RecordedStatement(
                triples=(f'{ADA}"{name}" .',),
                evidence=(
                    RecordedEvidence(
                        segment=f"{fictional.DOCUMENT}#entry.1",
                        start=0,
                        end=14,
                        quote="Ada of Elsewhy",
                    ),
                ),
                note="",
            ),
        ),
    )


def _first() -> ExtractionFacts:
    return fictional.agent_facts(output_entry=7).model_copy(
        update={
            "label_list": None,
            "annotations": (),
            "labels": (),
            "instance_data": _instance("Ada", entity_root=None),
        }
    )


def _correction(entry: int, base: ExtractionFacts, name: str, minutes: int) -> ExtractionFacts:
    root = base.instance_data.entity_root if base.instance_data else None
    return ExtractionFacts(
        project_id=fictional.PROJECT,
        thread_id=fictional.THREAD,
        output_entry=entry,
        recorded_at=fictional.AT + timedelta(minutes=minutes),
        document=fictional.DOCUMENT,
        instance_data=_instance(name, entity_root=root or str(base.source)),
        generation=HumanGeneration(
            kind="human_review",
            step_request_entry=entry - 1,
            step_key="correct",
            step=fictional.REVIEW_STEP,
            reviewer=fictional.REVIEWER,
            reviewed_output=str(base.source),
        ),
    )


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


async def _accept(knowledge: KnowledgeData, facts: ExtractionFacts) -> None:
    await knowledge.extractions.decide(
        facts.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=CURATOR
    )


async def test_accepting_older_supersedes_newer_in_the_same_call(knowledge: KnowledgeData) -> None:
    first = _first()
    await knowledge.extractions.record(first)
    await _accept(knowledge, first)
    older = _correction(11, first, "Ada of Elsewhy", minutes=1)
    newer = _correction(15, first, "Adelheid", minutes=2)
    await knowledge.extractions.record(older)
    await knowledge.extractions.record(newer)
    result = await knowledge.extractions.decide(
        older.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=CURATOR
    )
    assert result.record.state is CurationState.ACCEPTED
    assert result.superseded == (str(newer.source),)
    closed = await knowledge.extractions.view(newer.source)
    assert closed.state is CurationState.SUPERSEDED
    assert closed.decisions[-1].superseded_by == str(older.source)
    assert (
        closed.decisions[-1].comment == f"An earlier proposal, {older.source}, was merged instead"
    )
    stale = _correction(19, first, "Stale", minutes=3)
    await knowledge.extractions.record(stale)
    with pytest.raises(DmwError) as error:
        await _accept(knowledge, stale)
    assert error.value.code is ErrorCode.CORRECTION_BASE_STALE
    rejected = await knowledge.extractions.decide(
        stale.source, kind=CurationDecisionKind.REJECT, comment="Stale.", curator=CURATOR
    )
    assert rejected.record.state is CurationState.REJECTED


async def test_proposed_base_chain_is_included(knowledge: KnowledgeData) -> None:
    first = _first()
    await knowledge.extractions.record(first)
    await _accept(knowledge, first)
    sibling = _correction(9, first, "Sibling", minutes=0)
    await knowledge.extractions.record(sibling)
    base = _correction(11, first, "Base", minutes=1)
    candidate = _correction(15, base, "Candidate", minutes=2)
    await knowledge.extractions.record(base)
    await knowledge.extractions.record(candidate)
    await _accept(knowledge, candidate)
    closed = await knowledge.extractions.view(base.source)
    assert closed.state is CurationState.SUPERSEDED
    assert closed.decisions[-1].comment == f"Included in {candidate.source}, which was merged"
    assert (await knowledge.extractions.view(sibling.source)).state is CurationState.PROPOSED
    with pytest.raises(DmwError) as stale:
        await _accept(knowledge, sibling)
    assert stale.value.code is ErrorCode.CORRECTION_BASE_STALE


@pytest.mark.parametrize("stopped_at", [0, 1], ids=["before-superseding", "partway"])
async def test_an_answer_repeated_after_a_stop_completes_its_closures(
    knowledge: KnowledgeData, monkeypatch: pytest.MonkeyPatch, stopped_at: int
) -> None:
    # Spec: ADR-0026 slice 3a and K-9b: an acceptance answer repeated after a stop finds its
    # decision and only then reports success, once the proposals it closes are closed.
    first = _first()
    await knowledge.extractions.record(first)
    await _accept(knowledge, first)
    base = _correction(11, first, "Base", minutes=1)
    candidate = _correction(15, base, "Candidate", minutes=2)
    newer = _correction(19, first, "Newer", minutes=3)
    for facts in (base, candidate, newer):
        await knowledge.extractions.record(facts)
    answer = "thread:human-input:accept"
    closings = 0
    decide = MongoExtractionRecords.decide
    stop = "The fictional server stopped."

    async def stopping(
        records: MongoExtractionRecords, record: ExtractionRecord, decision: CurationDecision
    ) -> ExtractionRecord:
        nonlocal closings
        if decision.kind is CurationDecisionKind.SUPERSEDE:
            closings += 1
            if closings == stopped_at + 1:
                raise ConnectionError(stop)
        return await decide(records, record, decision)

    monkeypatch.setattr(MongoExtractionRecords, "decide", stopping)
    with pytest.raises(ConnectionError):
        await knowledge.extractions.decide(
            candidate.source,
            kind=CurationDecisionKind.ACCEPT,
            comment="",
            curator=CURATOR,
            answer_key=answer,
        )
    monkeypatch.undo()
    stopped = (await knowledge.extractions.view(candidate.source)).acceptance
    assert stopped is not None
    # Recorded after the acceptance, against the result it accepted: not its to close.
    later = _correction(23, candidate, "Later", minutes=4)
    await knowledge.extractions.record(later)

    for _ in range(2):
        repeated = await knowledge.extractions.decide(
            candidate.source,
            kind=CurationDecisionKind.ACCEPT,
            comment="",
            curator=UserId.generate(),
            answer_key=answer,
        )

        assert repeated.record.state is CurationState.ACCEPTED
        assert repeated.record.decisions == (stopped,)
        for closed, reason in (
            (base, f"Included in {candidate.source}, which was merged"),
            (newer, f"An earlier proposal, {candidate.source}, was merged instead"),
        ):
            record = await knowledge.extractions.view(closed.source)
            assert record.state is CurationState.SUPERSEDED
            (closing,) = record.decisions
            assert (closing.superseded_by, closing.comment) == (str(candidate.source), reason)
            assert (closing.curator, closing.at) == (stopped.curator, stopped.at)
        untouched = await knowledge.extractions.view(later.source)
        assert (untouched.state, untouched.decisions) == (CurationState.PROPOSED, ())


async def test_a_decision_given_together_closes_no_other_proposal(
    knowledge: KnowledgeData,
) -> None:
    # Spec: #100, #180 (Johannes, 13 Nov 19:58): a result decided together with others never
    # closes another proposal of its lineage, which only its own decision confirms. Module D
    # refuses it at its lineage read, and nothing is decided; one that closes nothing is
    # decided, marked, and its retry returns it as written, whatever the retry sends.
    first = _first()
    await knowledge.extractions.record(first)
    await _accept(knowledge, first)
    older = _correction(11, first, "Ada of Elsewhy", minutes=1)
    newer = _correction(15, first, "Adelheid", minutes=2)
    for facts in (older, newer):
        await knowledge.extractions.record(facts)
    bulk = BulkMark(bulk_id="bulk-1", size=2)

    with pytest.raises(DmwError) as refused:
        await knowledge.extractions.decide(
            older.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=CURATOR, bulk=bulk
        )
    assert refused.value.details["refusal"] == BulkDecisionRefusal.CLOSES_OTHER_PROPOSALS.value
    for facts in (older, newer):
        assert (await knowledge.extractions.view(facts.source)).decisions == ()

    answer = "thread:human-input:accept"
    for sent in (bulk, None):
        decided = await knowledge.extractions.decide(
            newer.source,
            kind=CurationDecisionKind.ACCEPT,
            comment="",
            curator=CURATOR,
            answer_key=answer,
            bulk=sent,
        )
        assert decided.record.state is CurationState.ACCEPTED
        (decision,) = decided.record.decisions
        assert decision.bulk == bulk
        assert decided.superseded == ()
    assert (await knowledge.extractions.view(older.source)).state is CurationState.PROPOSED

    # Sol r2 S1: a single answer that decided first under the same answer key is not this
    # decision's: D refuses to count it at its own replay, and keeps it as it was written.
    alone = "thread:human-input:reject"
    single = await knowledge.extractions.decide(
        older.source,
        kind=CurationDecisionKind.REJECT,
        comment="Fictional reason.",
        curator=CURATOR,
        answer_key=alone,
    )
    with pytest.raises(DmwError) as decided_alone:
        await knowledge.extractions.decide(
            older.source,
            kind=CurationDecisionKind.REJECT,
            comment="Fictional reason.",
            curator=CURATOR,
            answer_key=alone,
            bulk=bulk,
        )
    assert decided_alone.value.details["refusal"] == BulkDecisionRefusal.RESULT_DECIDED.value
    assert (await knowledge.extractions.view(older.source)).decisions == single.record.decisions


async def test_no_head_means_never_stale(knowledge: KnowledgeData) -> None:
    first = _first()
    await knowledge.extractions.record(first)
    candidate = _correction(11, first, "Candidate", minutes=1)
    await knowledge.extractions.record(candidate)
    await _accept(knowledge, candidate)
    assert (await knowledge.extractions.view(first.source)).state is CurationState.SUPERSEDED


async def test_a_correction_of_the_head_is_accepted_and_annotations_have_no_lineage(
    knowledge: KnowledgeData,
) -> None:
    first = _first()
    await knowledge.extractions.record(first)
    await _accept(knowledge, first)
    correction = _correction(11, first, "Adelheid", minutes=1)
    await knowledge.extractions.record(correction)

    await _accept(knowledge, correction)

    annotations = fictional.agent_facts(output_entry=21)
    await knowledge.extractions.record(annotations)
    assert await knowledge.extractions.lineage_head(annotations.source) is None


async def test_release_refuses_multiple_accepted_revisions_per_lineage(
    knowledge: KnowledgeData,
) -> None:
    # Spec: ADR-0025 §4: a new release holds at most one accepted revision per lineage.
    dataset = await new_dataset(
        knowledge,
        ProjectId.parse(fictional.PROJECT),
        DatasetMetadata(title="Fictional release", description="", licence="CC0", keywords=()),
        CURATOR,
    )
    dataset_id = DatasetId.parse(dataset.dataset_id)
    members = []
    problems = []
    for entry in (7, 21):
        first = _first().model_copy(update={"output_entry": entry})
        second = _correction(entry + 4, first, "Adelheid", minutes=1)
        head = _correction(entry + 8, second, "Ada of Elsewhy", minutes=2)
        for facts in (first, second, head):
            await knowledge.extractions.record(facts)
            await _accept(knowledge, facts)
        members.extend([first.key, second.key])
        problems.append(
            {
                "lineage": str(first.key),
                "reason": "multiple_revisions",
                "members": sorted([str(first.key), str(second.key)]),
                "accepted_head": str(head.key),
            }
        )

    with pytest.raises(DmwError) as error:
        await next_version(
            knowledge, dataset_id, members=members, expected_latest_version=0, actor=CURATOR
        )

    assert error.value.code is ErrorCode.DATASET_MEMBER_INVALID
    assert error.value.details == {"problems": sorted(problems, key=lambda p: str(p["lineage"]))}
    # The message is fixed text; clients render `details.problems` in their own language.
    assert not any(str(member) in error.value.message for member in members)
    assert (await knowledge.datasets.view(dataset_id)).versions == ()
    assert (await knowledge.datasets.record(dataset_id)).latest_version == 0


async def test_release_allows_head_or_older_revision_and_preserves_existing_versions(
    knowledge: KnowledgeData,
) -> None:
    # Spec: release-lineage brief permits an older accepted revision alone; K-5 freezes versions.
    first = _first()
    await knowledge.extractions.record(first)
    await _accept(knowledge, first)
    dataset = await new_dataset(
        knowledge,
        ProjectId.parse(fictional.PROJECT),
        DatasetMetadata(title="Fictional release", description="", licence="CC0", keywords=()),
        CURATOR,
    )
    dataset_id = DatasetId.parse(dataset.dataset_id)
    original = await next_version(
        knowledge, dataset_id, members=[first.key], expected_latest_version=0, actor=CURATOR
    )
    package = await knowledge.datasets.package(original, PackageFormat.N_QUADS)
    head = _correction(11, first, "Adelheid", minutes=1)
    await knowledge.extractions.record(head)
    await _accept(knowledge, head)

    for number, selected in enumerate((head, first), start=2):
        version = await next_version(
            knowledge,
            dataset_id,
            members=[selected.key],
            expected_latest_version=number - 1,
            actor=CURATOR,
        )
        assert [member.extraction for member in version.release.members] == [str(selected.key)]

    reread = await knowledge.datasets.version(dataset_id, 1)
    assert reread == original
    assert await knowledge.datasets.package(reread, PackageFormat.N_QUADS) == package


@pytest.mark.parametrize("instance_data", [False, True])
async def test_release_refuses_original_and_carried_revision(
    knowledge: KnowledgeData, *, instance_data: bool
) -> None:
    # Spec: ADR-0025 §4 also covers carried revisions, including original unindexed annotations.
    first = _first() if instance_data else fictional.agent_facts()
    await knowledge.extractions.record(first)
    await _accept(knowledge, first)
    carried = await knowledge.extractions.carry_forward(
        str(first.key),
        {
            index: CarriedAnchor(
                SegmentRef.parse(span.segment), span.start, span.start + len(span.quote)
            )
            for index, span in enumerate(evidence_spans(first))
        },
        CarriedForwardGeneration(
            revises=str(first.key),
            change_set_id=str(ChangeSetId.generate()),
            impact="unchanged",
            curator=str(CURATOR),
            at=fictional.AT,
            note="Fictional source unchanged.",
        ),
    )
    revision = carried.record.facts
    await knowledge.extractions.decide(
        revision.key, kind=CurationDecisionKind.ACCEPT, comment="", curator=CURATOR
    )
    dataset = await new_dataset(
        knowledge,
        ProjectId.parse(fictional.PROJECT),
        DatasetMetadata(title="Fictional release", description="", licence="CC0", keywords=()),
        CURATOR,
    )
    with pytest.raises(DmwError) as error:
        await next_version(
            knowledge,
            DatasetId.parse(dataset.dataset_id),
            members=[first.key, revision.key],
            expected_latest_version=0,
            actor=CURATOR,
        )
    assert error.value.code is ErrorCode.DATASET_MEMBER_INVALID
    assert error.value.details == {
        "problems": [
            {
                "lineage": str(first.key),
                "reason": "multiple_revisions",
                "members": [str(first.key), str(revision.key)],
                "accepted_head": str(revision.key),
            }
        ]
    }
