"""Spec (design note of 4 Nov 08:42, "What a scrapped change set owns"): over MongoDB, a change
set's erasure marker is stored and read back; only a record that carries it is deleted; the
review records of one change set go from every store that holds them (decisions, marks,
requests, check runs, conflict checks, impact decisions, term candidates, and its review
subject if the erased Runs claimed it) and no other change set's do; the comments and issues
about it or written in its review are named and never removed (Sol r1 S2, S3)."""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.persistence.mongo import MongoContentRecords
from dmw.content.public.versioning import ChangeSetErasure, ChangeSetRecord, ChangeSetState
from dmw.kernel.ids import ChangeSetId, CollectionId, ThreadId, UserId
from dmw.kernel.refs import GitObjectId
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.persistence.ports import DatabaseConnection

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

ACTOR: Final = UserId.generate()
REVIEW_STORES_BY_CHANGE_SET: Final = (
    "content_review_decisions",
    "content_review_marks",
    "content_review_requests",
    "content_check_runs",
    "content_conflict_checks",
    "content_impact_decisions",
    "content_term_candidates",
)
"""The stores the design note names, keyed by `change_set_id`; subjects are keyed by `_id`."""
DISCUSSION_STORES: Final = ("content_comments", "content_issues")


def _now() -> datetime:
    now = datetime.now(UTC)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


def _scrapped() -> ChangeSetRecord:
    return ChangeSetRecord(
        change_set_id=ChangeSetId.generate(),
        collection_id=CollectionId.generate(),
        title="Fictional change",
        target_branch_name="main",
        base_commit=GitObjectId("3b18e512dba79e4c8300dd08aeb37f8e728b8dad"),
        state=ChangeSetState.SCRAPPED,
        revision=3,
        opened_by=ACTOR,
        opened_at=_now(),
        merge=None,
        history=(),
    )


async def _seed(
    connection: DatabaseConnection, change_set_id: ChangeSetId, claimed_by: ThreadId
) -> None:
    for name in (*REVIEW_STORES_BY_CHANGE_SET, *DISCUSSION_STORES):
        await connection.document_collection(name).insert_one(
            {"_id": uuid.uuid4(), "change_set_id": change_set_id.value}
        )
    for name in DISCUSSION_STORES:  # about the change set itself, outside a review (Sol r1 S2)
        await connection.document_collection(name).insert_one(
            {"_id": uuid.uuid4(), "subject_kind": "change_set", "subject": str(change_set_id)}
        )
    await connection.document_collection("content_review_subjects").insert_one(
        {"_id": change_set_id.value, "thread_id": claimed_by.value}
    )


async def _count(connection: DatabaseConnection, name: str, change_set_id: ChangeSetId) -> int:
    key = "_id" if name == "content_review_subjects" else "change_set_id"
    return await connection.document_collection(name).count({key: change_set_id.value})


async def test_only_a_record_that_carries_the_marker_is_deleted(tmp_path: Path) -> None:
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        records = MongoContentRecords(connection)
        await records.ensure_ready()
        record = _scrapped()
        await records.change_sets.insert(record)

        assert not await records.change_sets.delete_erasing(record.change_set_id)
        marked = replace(
            record,
            erasing=ChangeSetErasure(by=ACTOR, at=_now()),
            revision=record.revision + 1,
        )
        await records.change_sets.replace(marked)
        assert await records.change_sets.find(record.change_set_id) == marked
        assert await records.change_sets.delete_erasing(record.change_set_id)
        assert await records.change_sets.find(record.change_set_id) is None
        assert not await records.change_sets.delete_erasing(record.change_set_id)


async def test_a_change_sets_review_records_go_from_every_store_and_its_discussion_stays(
    tmp_path: Path,
) -> None:
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        records = MongoContentRecords(connection)
        await records.ensure_ready()
        run, elsewhere = ThreadId.generate(), ThreadId.generate()
        erased, other, claimed = (
            ChangeSetId.generate(),
            ChangeSetId.generate(),
            ChangeSetId.generate(),
        )
        await _seed(connection, erased, run)
        await _seed(connection, other, run)
        await _seed(connection, claimed, elsewhere)

        assert len(await records.discussion_in(erased)) == 2 * len(DISCUSSION_STORES)
        await records.remove_review_records(erased, claimed_by=[run])
        await records.remove_review_records(claimed, claimed_by=[run])

        stores = (*REVIEW_STORES_BY_CHANGE_SET, "content_review_subjects")
        assert {name: await _count(connection, name, erased) for name in stores} == dict.fromkeys(
            stores, 0
        )
        assert {name: await _count(connection, name, other) for name in stores} == dict.fromkeys(
            stores, 1
        )
        assert await _count(connection, "content_review_subjects", claimed) == 1, (
            "another Thread's claim is that Thread's (Sol r1 S3)"
        )
        for name in DISCUSSION_STORES:
            assert await _count(connection, name, erased) == 1
        assert len(await records.discussion_in(erased)) == 2 * len(DISCUSSION_STORES)
        assert await records.discussion_in(ChangeSetId.generate()) == ()
