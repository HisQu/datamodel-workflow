"""Spec: who takes part in a reading round, and deleting one (Johannes, 18 Dec 15:11: "Add also
the flexibility features for this also as an issue so we won't have these problems in the
future"; 16:09: "Can we just completely delete the closed failed rounds"; issues #288, #292).
Each document has its own readers; a lead changes them while the round is open and adds or
removes leads at any time; a reader taken off keeps what they gave in the round's record, marked
in the export and out of the document's grid. A lead deletes a round only while it holds no
verdict and no comment; the record of who deleted it stays. Rounds stored before this change
read and upgrade as today's. MongoDB; fictional facts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.data import ItemRequest, MissingItem, RoundOpening, RoundState, Verdict
from dmw.data.knowledge.domain.reading_round_changes import ROUND_JUDGED
from dmw.data.knowledge.domain.reading_round_export import READER_REMOVED
from dmw.data.knowledge.domain.reading_rounds import Visibility
from dmw.data.knowledge.persistence.reading_rounds_mongo import READING_ROUNDS_COLLECTION_NAME
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.test_reading_rounds import (
    ADA_READER,
    BO_READER,
    ERROR_TYPES,
    LEAD,
    NO_TERMS,
    SLOT_TYPES,
    _two_statements,
    knowledge,  # noqa: F401 - the fixture
    opened_knowledge,
)
from tests.support import at

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.data import KnowledgeData, ReadingRound
    from dmw.kernel.persistence.ports import DatabaseConnection

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

CO_LEAD: Final = str(UserId.generate())


async def _two_documents(knowledge: KnowledgeData) -> ReadingRound:  # noqa: F811
    """Document 1 read by Ada and Bo, document 2 by Bo alone."""
    facts = _two_statements()
    await knowledge.extractions.record(facts)
    sources = (str(facts.key),)
    return await knowledge.reading_rounds.open(
        fictional.PROJECT,
        LEAD,
        RoundOpening(
            title="Fictional round",
            annotators=(ADA_READER, BO_READER),
            items=(
                ItemRequest(sources, None, assembled=False),
                ItemRequest(sources, None, assembled=False, readers=(BO_READER,)),
            ),
            error_types=ERROR_TYPES,
            comment_required_for=("other",),
            slot_types=SLOT_TYPES,
            blind=True,
        ),
    )


async def _accept(knowledge: KnowledgeData, round_id: str, reader: str, item: int) -> None:  # noqa: F811
    await knowledge.reading_rounds.judge(
        round_id, reader, item, 1, Verdict.ACCEPT, classes=NO_TERMS, error_type=None, comment=""
    )


async def test_each_document_is_read_by_its_own_readers(knowledge: KnowledgeData) -> None:  # noqa: F811
    opened = await _two_documents(knowledge)
    rounds = knowledge.reading_rounds

    with pytest.raises(DmwError) as refused:
        await _accept(knowledge, opened.round_id, ADA_READER, 2)
    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND, "not Ada's document"
    with pytest.raises(DmwError):
        await rounds.item(opened.round_id, ADA_READER, 2, NO_TERMS)
    rows = (await rounds.export(opened.round_id, LEAD, NO_TERMS)).statements
    assert {(row.item, row.annotator) for row in rows} == {
        (1, ADA_READER),
        (1, BO_READER),
        (2, BO_READER),
    }, "each document's grid holds its own readers"


async def test_a_removed_reader_keeps_their_verdicts_in_the_record_marked(
    knowledge: KnowledgeData,  # noqa: F811
) -> None:
    opened = await _two_documents(knowledge)
    rounds = knowledge.reading_rounds
    await _accept(knowledge, opened.round_id, ADA_READER, 1)
    missing = (MissingItem(quote="Ada", slot_type="person"),)
    await rounds.save_reading(opened.round_id, ADA_READER, 1, missing=missing, seconds_added=5)

    await rounds.change_people(
        opened.round_id, LEAD, [LEAD], [[BO_READER], [BO_READER]], by_right=True
    )

    with pytest.raises(DmwError) as gone:
        await rounds.view(opened.round_id, ADA_READER)
    assert gone.value.code is ErrorCode.RESOURCE_NOT_FOUND, "she reads the round no more"
    seen = await rounds.item(opened.round_id, LEAD, 1, NO_TERMS)
    assert [verdict.annotator for verdict in seen.verdicts] == [ADA_READER]
    export = await rounds.export(opened.round_id, LEAD, NO_TERMS)
    assert [
        (row.item, row.statement, row.annotator, row.reader_state, row.verdict)
        for row in export.statements
    ] == [
        (1, 1, BO_READER, "", ""),
        (1, 1, ADA_READER, READER_REMOVED, "accept"),
        (1, 2, BO_READER, "", ""),
        (2, 1, BO_READER, "", ""),
        (2, 2, BO_READER, "", ""),
    ], "her verdict as given, marked; no empty cells for her"
    assert [(row.annotator, row.reader_state) for row in export.missing_items] == [
        (ADA_READER, READER_REMOVED)
    ]


async def test_leads_and_readers_change_at_any_time_and_a_lead_may_read(
    knowledge: KnowledgeData,  # noqa: F811
) -> None:
    """The owner, 19 Dec: "we want to be able to flexibly assign leaders and readers mid round
    multiple and no restrictions"."""
    opened = await _two_documents(knowledge)
    rounds = knowledge.reading_rounds
    with pytest.raises(DmwError) as not_lead:
        await rounds.change_people(opened.round_id, BO_READER, [BO_READER], [[BO_READER]] * 2)
    assert not_lead.value.code is ErrorCode.PERMISSION_DENIED

    # The lead reads document 2 too, a second lead joins, document 1 has no reader for now.
    both = [[], [BO_READER, LEAD]]
    await rounds.change_people(opened.round_id, LEAD, [LEAD, CO_LEAD], both, by_right=True)
    await _accept(knowledge, opened.round_id, LEAD, 2)
    with pytest.raises(DmwError) as unread:
        await _accept(knowledge, opened.round_id, LEAD, 1)
    assert unread.value.code is ErrorCode.PERMISSION_DENIED, "a lead judges only where they read"
    await _accept(knowledge, opened.round_id, BO_READER, 2)
    seen = await rounds.item(opened.round_id, LEAD, 2, NO_TERMS)
    assert {v.annotator for v in seen.verdicts} == {LEAD, BO_READER}, "a lead sees everyone's"
    assert {
        v.annotator for v in (await rounds.item(opened.round_id, BO_READER, 2, NO_TERMS)).verdicts
    } == {BO_READER}, "the round stays blind to a reader who does not lead"

    await rounds.close(opened.round_id, CO_LEAD)
    with pytest.raises(DmwError) as named_only:
        await rounds.change_people(opened.round_id, CO_LEAD, [CO_LEAD], [[ADA_READER], []])
    assert named_only.value.code is ErrorCode.PERMISSION_DENIED, "people are the right's"
    after = await rounds.change_people(
        opened.round_id, CO_LEAD, [CO_LEAD], [[ADA_READER], []], by_right=True
    )
    assert (after.leads, [item.readers for item in after.items]) == (
        (CO_LEAD,),
        [(ADA_READER,), ()],
    ), "a closed round still changes hands and readers"


async def test_who_holds_the_right_manages_a_round_and_leads_it_once_named(
    knowledge: KnowledgeData,  # noqa: F811
) -> None:
    """Module A's right to run reading rounds (`by_right`) lists and manages every round of the
    project; reading its verdicts, closing and exporting are its named leads' (22 Dec)."""
    opened = await _two_documents(knowledge)
    rounds = knowledge.reading_rounds
    with pytest.raises(DmwError):
        await rounds.view(opened.round_id, CO_LEAD)
    assert opened.round_id not in {
        r.round_id for r in await rounds.of_person(fictional.PROJECT, CO_LEAD)
    }

    listed = await rounds.of_person(fictional.PROJECT, CO_LEAD, by_right=True)
    assert opened.round_id in {r.round_id for r in listed}
    managed = await rounds.view(opened.round_id, CO_LEAD, by_right=True)
    assert managed.may_delete
    assert managed.visibility is Visibility.NONE
    with pytest.raises(DmwError) as refused:
        await rounds.close(opened.round_id, CO_LEAD, by_right=True)
    assert refused.value.code is ErrorCode.PERMISSION_DENIED, "the right closes nothing"
    found = (MissingItem(description="A date is missing.", slot_type="person"),)
    await rounds.save_reading(opened.round_id, ADA_READER, 1, missing=found, seconds_added=0)
    reruns = knowledge.round_reruns
    await reruns.stage(opened.round_id, ADA_READER, 1)
    with pytest.raises(DmwError) as unnamed:
        await reruns.start(opened.round_id, CO_LEAD, 1, ADA_READER, by_right=True)
    assert unnamed.value.code is ErrorCode.PERMISSION_DENIED, "nor reruns a reader's sent items"
    both = [[ADA_READER, CO_LEAD], [BO_READER]]
    await rounds.change_people(opened.round_id, CO_LEAD, [LEAD], both, by_right=True)
    sent = await reruns.of_item(opened.round_id, CO_LEAD, 1, by_right=True)
    assert sent.staged == (), "a holder who reads sees only their own sent items"
    await rounds.change_people(
        opened.round_id, CO_LEAD, [CO_LEAD], [[ADA_READER], [BO_READER]], by_right=True
    )
    await rounds.close(opened.round_id, CO_LEAD)


async def test_a_lead_deletes_a_round_only_while_nobody_judged_or_commented(
    knowledge: KnowledgeData,  # noqa: F811
) -> None:
    rounds = knowledge.reading_rounds
    judged, commented, empty = [await _two_documents(knowledge) for _ in range(3)]
    await _accept(knowledge, judged.round_id, BO_READER, 2)
    comment = (MissingItem(description="A person is missing.", slot_type="person"),)
    await rounds.save_reading(commented.round_id, BO_READER, 1, missing=comment, seconds_added=0)
    await rounds.save_reading(empty.round_id, ADA_READER, 1, missing=(), seconds_added=9)

    for kept in (judged, commented):
        assert not (await rounds.view(kept.round_id, LEAD, by_right=True)).may_delete
        with pytest.raises(DmwError) as refused:
            await rounds.delete(kept.round_id, LEAD, by_right=True)
        assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
        assert refused.value.details["reason"] == ROUND_JUDGED
    assert (await rounds.view(empty.round_id, LEAD, by_right=True)).may_delete
    assert not (await rounds.view(empty.round_id, LEAD)).may_delete, "a name alone does not delete"
    assert not (await rounds.view(empty.round_id, ADA_READER)).may_delete
    with pytest.raises(DmwError) as reader:
        await rounds.delete(empty.round_id, ADA_READER)
    assert reader.value.code is ErrorCode.PERMISSION_DENIED
    with pytest.raises(DmwError) as named:
        await rounds.delete(empty.round_id, LEAD)
    assert named.value.code is ErrorCode.PERMISSION_DENIED, "a lead's name alone deletes nothing"

    await rounds.delete(empty.round_id, LEAD, by_right=True)

    listed = await rounds.of_person(fictional.PROJECT, LEAD)
    assert empty.round_id not in {each.round_id for each in listed}
    with pytest.raises(DmwError) as gone:
        await rounds.view(empty.round_id, LEAD)
    assert gone.value.code is ErrorCode.RESOURCE_NOT_FOUND
    record = await knowledge.records.reading_rounds.find(empty.round_id)
    assert record is not None
    assert (record.state, record.deleted and record.deleted.by) == (RoundState.DELETED, LEAD)


async def test_a_round_stored_with_one_lead_reads_and_upgrades_as_todays(tmp_path: Path) -> None:
    """Live holds rounds of the former shape: one `lead`, the round's `annotators`."""
    async with opened_knowledge(tmp_path) as (knowledge, connection):  # noqa: F811
        await _former_round_upgrades(knowledge, connection)


async def _former_round_upgrades(
    knowledge: KnowledgeData,  # noqa: F811
    connection: DatabaseConnection,
) -> None:
    opened = await _two_documents(knowledge)
    stored = opened.model_dump(mode="json")
    former = {
        **{key: value for key, value in stored.items() if key != "leads"},
        "lead": LEAD,
        "annotators": [ADA_READER, BO_READER],
        "items": [{k: v for k, v in item.items() if k != "readers"} for item in stored["items"]],
    }
    collection = connection.document_collection(READING_ROUNDS_COLLECTION_NAME)
    await collection.update_one({"_id": opened.round_id}, {"$set": {"round": former}})

    read = await knowledge.records.reading_rounds.find(opened.round_id)
    assert read is not None
    assert read.leads == (LEAD,)
    assert [item.readers for item in read.items] == [(ADA_READER, BO_READER)] * 2
    rounds = knowledge.records.reading_rounds
    assert (await rounds.upgrade_stored(), await rounds.upgrade_stored()) == (1, 0)
    upgraded = await collection.find_one({"_id": opened.round_id})
    assert upgraded is not None
    stored_round = at(upgraded, "round")
    assert isinstance(stored_round, dict)
    assert (stored_round["leads"], "lead" in stored_round) == ([LEAD], False)

    # A people change that reaches a round before the start's upgrade replaces the former shape.
    await collection.update_one({"_id": opened.round_id}, {"$set": {"round": former}})
    readers = [[ADA_READER], [BO_READER]]
    await knowledge.reading_rounds.change_people(
        opened.round_id, LEAD, [LEAD, CO_LEAD], readers, by_right=True
    )
    assert await rounds.upgrade_stored() == 0
    changed = await rounds.find(opened.round_id)
    assert changed is not None
    assert (changed.leads, [item.readers for item in changed.items]) == (
        (LEAD, CO_LEAD),
        [(ADA_READER,), (BO_READER,)],
    )
