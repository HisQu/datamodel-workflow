"""The MongoDB adapters of the content records, and the whole module over a real database."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.content import build_content_module
from dmw.content.domain.change_sets import KeyedCommit
from dmw.content.persistence.change_sets_mongo import CHANGE_SETS_COLLECTION_NAME
from dmw.content.persistence.mongo import MongoContentRecords
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.reviews import (
    ReviewDecision,
    ReviewDecisionId,
    ReviewDecisionKind,
    ThreadAnswer,
)
from dmw.content.public.versioning import (
    ChangeSetEvent,
    ChangeSetHistoryEntry,
    ChangeSetMergeFacts,
    ChangeSetRecord,
    ChangeSetState,
    CollectionKind,
    CollectionRecord,
)
from dmw.data import build_check_engine
from dmw.kernel.data_volume import DataVolume
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId, ThreadId, UserId
from dmw.kernel.refs import GitObjectId, SegmentPath, SegmentRef, ThreadEntryRef
from dmw.threads import ThreadsStepCatalogue
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.content.support import FixedProjectCurators

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

COMMIT = GitObjectId("3b18e512dba79e4c8300dd08aeb37f8e728b8dad")
ACTOR = UserId.generate()


def _now() -> datetime:
    now = datetime.now(UTC)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


def _change_set(collection_id: CollectionId) -> ChangeSetRecord:
    return ChangeSetRecord(
        change_set_id=ChangeSetId.generate(),
        collection_id=collection_id,
        title="Fictional change",
        target_branch_name="main",
        base_commit=COMMIT,
        state=ChangeSetState.OPEN,
        revision=1,
        opened_by=ACTOR,
        opened_at=_now(),
        merge=None,
        history=(),
    )


async def test_collection_and_item_location_records_round_trip(tmp_path: Path) -> None:
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        records = MongoContentRecords(connection)
        await records.ensure_ready()
        record = CollectionRecord(
            collection_id=CollectionId.generate(),
            project_id=ProjectId.generate(),
            kind=CollectionKind.CORPUS,
            name="Fictional register",
            created_by=ACTOR,
            created_at=_now(),
        )
        await records.collections.insert(record)
        item_ids = [ItemId.generate() for _ in range(130)]
        await records.item_locations.register(record.collection_id, item_ids)
        await records.item_locations.register(record.collection_id, item_ids[:3])  # again

        assert await records.collections.find(record.collection_id) == record
        assert await records.collections.list_for_project(
            record.project_id, CollectionKind.CORPUS
        ) == [record]
        with pytest.raises(DmwError) as raised:
            await records.collections.insert(record)
        assert raised.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
        assert await records.item_locations.collection_of(item_ids[-1]) == record.collection_id
        assert await records.item_locations.collection_of(ItemId.generate()) is None
        # Scoped (#216 cut 3, S2): an item of another collection reads as one that does not exist.
        own = (record.collection_id,)
        assert await records.item_locations.lives_in(item_ids[-1], own)
        assert not await records.item_locations.lives_in(item_ids[-1], (CollectionId.generate(),))
        assert not await records.item_locations.lives_in(ItemId.generate(), own)


async def test_change_set_record_replace_expects_the_previous_revision(tmp_path: Path) -> None:
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        records = MongoContentRecords(connection)
        await records.ensure_ready()
        record = _change_set(CollectionId.generate())
        await records.change_sets.insert(record)
        entry = ChangeSetHistoryEntry(
            event=ChangeSetEvent.MERGE, actor=ACTOR, at=_now(), reason="Fine"
        )
        merged = record.after(entry, merge=ChangeSetMergeFacts(COMMIT, COMMIT))
        sent_back = record.after(
            ChangeSetHistoryEntry(
                event=ChangeSetEvent.SEND_BACK, actor=ACTOR, at=_now(), reason="No"
            )
        )

        outcomes = await asyncio.gather(
            records.change_sets.replace(merged),
            records.change_sets.replace(sent_back),
            return_exceptions=True,
        )

        failures = [outcome for outcome in outcomes if isinstance(outcome, DmwError)]
        assert len(failures) == 1, "two writers on one revision: exactly one wins"
        assert failures[0].code is ErrorCode.CONTENT_VERSION_CONFLICT
        stored = await records.change_sets.find(record.change_set_id)
        assert stored in (merged, sent_back)


async def test_corpus_import_and_lookup_over_mongodb(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    async with mongo_test_connection(settings) as connection:
        content = build_content_module(
            settings.content,
            connection,
            data_volume=DataVolume.of(settings.content),
            check_engine=build_check_engine(settings.data.checks),
            step_catalogue=ThreadsStepCatalogue(),
            iri_base=settings.data.identifiers.iri_base,
            project_curators=FixedProjectCurators(),
        )
        corpus = await content.corpora.create_corpus(
            project_id=ProjectId.generate(),
            name="Fictional register",
            segmentation=REGISTER_SEGMENTATION,
            actor=ACTOR,
        )
        result = await content.corpora.import_documents(
            corpus_id=corpus.record.collection_id,
            request=CorpusImportRequest(
                records=REGISTER_RECORDS, mode=ImportMode.REPLACE_ALL, segmentation=None
            ),
            expected_version=None,
            actor=ACTOR,
        )
        listing = await content.corpora.list_documents(result.version, offset=0, limit=10)
        first = listing.documents[0]

        segment = await content.corpora.open_segment(
            SegmentRef(first.reference, SegmentPath.parse("subentry.1"))
        )

        assert [entry.key for entry in listing.documents] == ["1/1", "1/2", "1/3"]
        assert segment.text == "1. Asks for a benefice in Sonstwo; granted."
        assert (await content.corpora.corpus_of_item(first.reference.item_id)) == corpus.record
        await content.search_preparation.until_prepared(0)  # nothing here searches


async def test_proposal_key_uniqueness_and_round_trip_over_mongodb(tmp_path: Path) -> None:
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        records = MongoContentRecords(connection)
        await records.ensure_ready()
        first = replace(
            _change_set(CollectionId.generate()), client_key="capture", proposal_ready=False
        )
        second = replace(first, change_set_id=ChangeSetId.generate())
        outcomes = await asyncio.gather(
            records.change_sets.insert(first),
            records.change_sets.insert(second),
            return_exceptions=True,
        )
        failures = [result for result in outcomes if isinstance(result, DmwError)]
        assert len(failures) == 1
        assert failures[0].code is ErrorCode.RESOURCE_ALREADY_EXISTS
        stored = await records.change_sets.find_by_client_key(first.collection_id, ACTOR, "capture")
        assert stored in (first, second)
        assert stored is not None
        assert not stored.proposal_ready
        # Scope includes both the collection and the author; absent keys are unrestricted.
        await records.change_sets.insert(
            replace(second, change_set_id=ChangeSetId.generate(), opened_by=UserId.generate())
        )
        await records.change_sets.insert(
            replace(
                second, change_set_id=ChangeSetId.generate(), collection_id=CollectionId.generate()
            )
        )
        await records.change_sets.insert(
            replace(second, change_set_id=ChangeSetId.generate(), client_key=None)
        )
        await records.change_sets.insert(
            replace(second, change_set_id=ChangeSetId.generate(), client_key=None)
        )


async def test_a_keyed_commit_keeps_its_author_and_one_kept_before_reads_without(
    tmp_path: Path,
) -> None:
    """A keyed write's author round-trips with it; a record stored before the author was
    reads as it is, with no author, so no caller takes it as its own (8 Dec 17:24)."""
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        records = MongoContentRecords(connection)
        await records.ensure_ready()
        keyed = replace(
            _change_set(CollectionId.generate()),
            last_keyed_commit=KeyedCommit("fictional-key", COMMIT, author=ACTOR),
        )
        await records.change_sets.insert(keyed)
        assert await records.change_sets.find(keyed.change_set_id) == keyed

        stored = connection.document_collection(CHANGE_SETS_COLLECTION_NAME)
        await stored.update_one(
            {"_id": keyed.change_set_id.value}, {"$unset": {"last_keyed_commit.author": ""}}
        )
        before = await records.change_sets.find(keyed.change_set_id)
        assert before == replace(
            keyed, last_keyed_commit=KeyedCommit("fictional-key", COMMIT, author=None)
        )


async def test_decisions_and_outbox_in_the_change_set_record_over_mongodb(
    tmp_path: Path,
) -> None:
    """ADR-0026 option A: a decision and the outbox round-trip in the record, are copied and
    cleared without a revision change, and a record stored before the fields still reads."""
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        records = MongoContentRecords(connection)
        await records.ensure_ready()
        record = _change_set(CollectionId.generate())
        answer = ThreadAnswer(
            key="human-input:fictional",
            request=ThreadEntryRef(thread_id=ThreadId.generate(), entry_number=4),
        )
        decision = ReviewDecision(
            decision_id=ReviewDecisionId.generate(),
            change_set_id=record.change_set_id,
            reviewed_head=COMMIT,
            reviewer=ACTOR,
            kind=ReviewDecisionKind.APPROVE,
            covered_items=frozenset(),
            comment="Fictional approval.",
            acknowledgement=None,
            at=_now(),
            thread_answer=answer,
        )
        holding = replace(
            record,
            pending_decisions=(decision,),
            undelivered_outcomes=(0,),
            undelivered_answers=(answer.key,),
        )
        await records.change_sets.insert(holding)
        assert await records.change_sets.find(record.change_set_id) == holding
        assert record.change_set_id in {
            r.change_set_id for r in await records.change_sets.list_with_outbox(100)
        }

        await records.review_decisions.insert(decision)
        await records.review_decisions.insert(decision)  # copied again: nothing changes
        assert await records.review_decisions.list_for(record.change_set_id) == [decision]
        assert (
            await records.review_decisions.find_by_answer_key(record.change_set_id, answer.key)
            == decision
        )
        await records.change_sets.clear_pending_decisions(
            record.change_set_id, [decision.decision_id]
        )
        await records.change_sets.clear_delivered(
            record.change_set_id, outcomes=(0,), answers=(answer.key,)
        )
        cleared = await records.change_sets.find(record.change_set_id)
        assert cleared == record, "cleared, revision as it was"
        assert record.change_set_id not in {
            r.change_set_id for r in await records.change_sets.list_with_outbox(100)
        }

        old = _change_set(CollectionId.generate())
        await records.change_sets.insert(old)
        stored = connection.document_collection(CHANGE_SETS_COLLECTION_NAME)
        await stored.update_one(
            {"_id": old.change_set_id.value},
            {
                "$unset": {
                    "pending_decisions": "",
                    "undelivered_outcomes": "",
                    "undelivered_answers": "",
                }
            },
        )
        assert await records.change_sets.find(old.change_set_id) == old


async def test_a_pending_proposal_is_listed_only_when_asked_over_mongodb(
    tmp_path: Path,
) -> None:
    """D-11: a keyed proposal still taking commits but not ready is its retry's alone, so the
    listing leaves it out unless asked, and the limit counts what it lists. A closed one,
    and one stored before `proposal_ready`, are listed."""
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        records = MongoContentRecords(connection)
        await records.ensure_ready()
        collection_id, start = CollectionId.generate(), _now()

        def opened(minutes: int, state: ChangeSetState, *, ready: bool) -> ChangeSetRecord:
            return replace(
                _change_set(collection_id),
                state=state,
                proposal_ready=ready,
                opened_at=start + timedelta(minutes=minutes),
            )

        stored_before = opened(0, ChangeSetState.OPEN, ready=True)
        ready = opened(1, ChangeSetState.OPEN, ready=True)
        pending = opened(2, ChangeSetState.OPEN, ready=False)
        sent_back = opened(3, ChangeSetState.SENT_BACK, ready=False)
        merged = opened(4, ChangeSetState.MERGED, ready=False)
        for record in (stored_before, ready, pending, sent_back, merged):
            await records.change_sets.insert(record)
        await connection.document_collection(CHANGE_SETS_COLLECTION_NAME).update_one(
            {"_id": stored_before.change_set_id.value}, {"$unset": {"proposal_ready": ""}}
        )
        listed = records.change_sets.list_for_collection

        assert await listed(collection_id, None, 10) == [merged, ready, stored_before]
        assert await listed(collection_id, ChangeSetState.OPEN, 1) == [ready]
        assert await listed(collection_id, ChangeSetState.SENT_BACK, 10) == []
        assert await listed(collection_id, None, 10, with_pending_proposals=True) == [
            merged,
            sent_back,
            pending,
            ready,
            stored_before,
        ]
