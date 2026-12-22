"""Spec: the documents of an open reading round change while it is read (knowledge-data.md, "The
documents of an open round"; C-B3). A document added comes after the ones there, whose numbers
stay, so every verdict stays with its document. One that nobody reads is out of the reading: what
was given on it is kept, and counts again once its readers read it again. Changes to a round that
meet are both kept, or the later one is refused. MongoDB; fictional facts only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.data import ItemRequest, MissingItem, RoundRerun, RoundState, Verdict
from dmw.data.knowledge.domain.reading_round_export import READER_REMOVED
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ThreadId, UserId
from dmw.kernel.persistence.mongo import MongoDocumentCollection
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.test_reading_round_people import CO_LEAD, _accept, _two_documents
from tests.data.knowledge.test_reading_rounds import (
    ADA_READER,
    BO_READER,
    LEAD,
    NO_TERMS,
    _two_statements,
    knowledge,  # noqa: F401 - the fixture
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.data import ExtractionFacts, KnowledgeData, ReadingRound
    from dmw.data.knowledge.domain.reading_rounds import RoundItem
    from dmw.kernel.persistence.documents import Document

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _another(knowledge: KnowledgeData, entry: int = 9) -> ItemRequest:  # noqa: F811
    """A result no round reads yet, to add."""
    facts: ExtractionFacts = _two_statements().model_copy(update={"output_entry": entry})
    await knowledge.extractions.record(facts)
    return ItemRequest((str(facts.key),), None, assembled=False)


async def _distinct_documents(knowledge: KnowledgeData) -> ReadingRound:  # noqa: F811
    """Document 1 read by Ada and Bo, document 2, another result, by both."""
    opened = await _two_documents(knowledge)
    request = await _another(knowledge)
    return await knowledge.reading_rounds.add_documents(
        opened.round_id, LEAD, [request], by_right=True
    )


async def _items(knowledge: KnowledgeData, opened: ReadingRound) -> tuple[RoundItem, ...]:  # noqa: F811
    """The round's documents now, in order, as its lead is told of them."""
    view = await knowledge.reading_rounds.view(opened.round_id, LEAD)
    assert list(view.documents) == list(range(1, len(view.documents) + 1))
    return tuple(view.documents.values())


async def test_an_added_document_comes_last_for_everyone_who_reads_in_the_round(
    knowledge: KnowledgeData,  # noqa: F811
) -> None:
    opened = await _two_documents(knowledge)
    rounds = knowledge.reading_rounds
    await _accept(knowledge, opened.round_id, BO_READER, 2)
    request = await _another(knowledge)
    named = ItemRequest(
        (await _another(knowledge, 11)).sources, None, assembled=False, readers=(BO_READER,)
    )

    await rounds.add_documents(opened.round_id, LEAD, [request, named], by_right=True)

    now = await _items(knowledge, opened)
    assert now[:2] == opened.items, "the documents there keep their numbers and readers"
    assert [(item.sources, item.readers) for item in now[2:]] == [
        (request.sources, (ADA_READER, BO_READER)),
        (named.sources, (BO_READER,)),
    ]
    await _accept(knowledge, opened.round_id, ADA_READER, 3)
    rows = (await rounds.export(opened.round_id, LEAD, NO_TERMS)).statements
    assert {(row.item, row.annotator) for row in rows if row.verdict} == {
        (2, BO_READER),
        (3, ADA_READER),
    }


async def test_a_document_is_in_a_round_once_with_the_same_result_also_while_nobody_reads_it(
    knowledge: KnowledgeData,  # noqa: F811
) -> None:
    opened = await _distinct_documents(knowledge)
    rounds = knowledge.reading_rounds
    again = ItemRequest(opened.items[2].sources, None, assembled=False)
    readers = [item.readers for item in opened.items[:2]]
    await rounds.change_people(opened.round_id, LEAD, [LEAD], [*readers, ()], by_right=True)
    fresh = await _another(knowledge, 13)

    for requests in ([again], [fresh, fresh]):
        with pytest.raises(DmwError) as refused:
            await rounds.add_documents(opened.round_id, LEAD, requests, by_right=True)
        assert refused.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
        assert refused.value.details["reason"] == "reading_document_in_round"

    # One result read on two documents is two documents to read.
    other = f"{ItemId.generate()}@{'c' * 40}"
    both = _two_statements().model_copy(
        update={"output_entry": 15, "documents": tuple(sorted((fictional.DOCUMENT, other)))}
    )
    await knowledge.extractions.record(both)
    each = [ItemRequest((str(both.key),), name, assembled=False) for name in both.documents]
    assert len((await rounds.add_documents(opened.round_id, LEAD, each, by_right=True)).items) == 5


async def test_only_who_holds_the_right_adds_and_only_to_an_open_round(
    knowledge: KnowledgeData,  # noqa: F811
) -> None:
    opened = await _two_documents(knowledge)
    rounds = knowledge.reading_rounds
    request = await _another(knowledge)
    for person in (LEAD, BO_READER):
        with pytest.raises(DmwError) as unheld:
            await rounds.add_documents(opened.round_id, person, [request])
        assert unheld.value.code is ErrorCode.PERMISSION_DENIED

    await rounds.close(opened.round_id, LEAD)

    with pytest.raises(DmwError) as late:
        await rounds.add_documents(opened.round_id, LEAD, [request], by_right=True)
    assert late.value.details["reason"] == "reading_round_closed"


async def test_what_was_given_on_a_document_nobody_reads_is_kept_and_counts_again(
    knowledge: KnowledgeData,  # noqa: F811
) -> None:
    opened = await _distinct_documents(knowledge)
    rounds = knowledge.reading_rounds
    await _accept(knowledge, opened.round_id, ADA_READER, 1)
    await _accept(knowledge, opened.round_id, BO_READER, 3)
    missing = (MissingItem(quote="Ada", slot_type="person"),)
    await rounds.save_reading(opened.round_id, ADA_READER, 1, missing=missing, seconds_added=5)
    before = await rounds.export(opened.round_id, LEAD, NO_TERMS)
    readers = [item.readers for item in opened.items]

    out = [(), *readers[1:]]
    await rounds.change_people(opened.round_id, LEAD, [LEAD], out, by_right=True)

    export = await rounds.export(opened.round_id, LEAD, NO_TERMS)
    assert [
        (row.annotator, row.verdict, row.reader_state) for row in export.statements if row.item == 1
    ] == [(ADA_READER, "accept", READER_REMOVED)], "as given, and no empty cells"
    assert [(row.annotator, row.quote) for row in export.missing_items] == [(ADA_READER, "Ada")]
    assert [row for row in export.statements if row.item == 3] == [
        row for row in before.statements if row.item == 3
    ], "the other documents' verdicts stay theirs"

    await rounds.change_people(opened.round_id, LEAD, [LEAD], readers, by_right=True)
    assert await rounds.export(opened.round_id, LEAD, NO_TERMS) == before


@pytest.fixture
def meanwhile(monkeypatch: pytest.MonkeyPatch) -> list[Callable[[], Awaitable[object]]]:
    """What others store right after the next reads of a round, before its reader goes on: one of
    these per read, on the real collection."""
    others: list[Callable[[], Awaitable[object]]] = []
    read = MongoDocumentCollection.find_one

    async def read_then_others(self: MongoDocumentCollection, query: Document) -> Document | None:
        found = await read(self, query)
        if others and found is not None and "round" in found:
            await others.pop(0)()
        return found

    monkeypatch.setattr(MongoDocumentCollection, "find_one", read_then_others)
    return others


async def test_a_change_of_readers_never_drops_a_document_added_meanwhile(
    knowledge: KnowledgeData,  # noqa: F811
    meanwhile: list[Callable[[], Awaitable[object]]],
) -> None:
    opened = await _two_documents(knowledge)
    rounds = knowledge.reading_rounds
    request = await _another(knowledge)
    meanwhile.append(lambda: rounds.add_documents(opened.round_id, LEAD, [request], by_right=True))

    with pytest.raises(DmwError) as changed:
        await rounds.change_people(
            opened.round_id, LEAD, [LEAD], [[BO_READER], [BO_READER]], by_right=True
        )

    assert changed.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION, "reload and try again"
    now = await _items(knowledge, opened)
    assert [item.sources for item in now[2:]] == [request.sources]
    assert now[:2] == opened.items


async def test_an_export_holds_the_documents_it_started_with(
    knowledge: KnowledgeData,  # noqa: F811
    meanwhile: list[Callable[[], Awaitable[object]]],
) -> None:
    opened = await _two_documents(knowledge)
    rounds = knowledge.reading_rounds
    request = await _another(knowledge)
    missing = (MissingItem(quote="Ada", slot_type="person"),)

    async def added_and_read() -> None:
        await rounds.add_documents(opened.round_id, LEAD, [request], by_right=True)
        await rounds.save_reading(opened.round_id, BO_READER, 3, missing=missing, seconds_added=1)
        await rounds.save_reading(opened.round_id, BO_READER, 2, missing=missing, seconds_added=1)
        await _accept(knowledge, opened.round_id, BO_READER, 3)

    meanwhile.append(added_and_read)
    export = await rounds.export(opened.round_id, LEAD, NO_TERMS)

    assert {row.item for row in export.statements} == {1, 2}
    assert [row.item for row in export.missing_items] == [2]
    after = await rounds.export(opened.round_id, LEAD, NO_TERMS)
    assert [row.item for row in after.missing_items] == [2, 3], "the next one has it"


async def test_two_documents_added_at_once_are_both_there(
    knowledge: KnowledgeData,  # noqa: F811
    meanwhile: list[Callable[[], Awaitable[object]]],
) -> None:
    opened = await _two_documents(knowledge)
    rounds = knowledge.reading_rounds
    first, second = await _another(knowledge), await _another(knowledge, 11)
    meanwhile.append(lambda: rounds.add_documents(opened.round_id, LEAD, [first], by_right=True))

    await rounds.add_documents(opened.round_id, LEAD, [second], by_right=True)

    now = await _items(knowledge, opened)
    assert [item.sources for item in now[2:]] == [first.sources, second.sources]


async def test_no_document_enters_a_round_closed_meanwhile(
    knowledge: KnowledgeData,  # noqa: F811
    meanwhile: list[Callable[[], Awaitable[object]]],
) -> None:
    opened = await _two_documents(knowledge)
    rounds = knowledge.reading_rounds
    request = await _another(knowledge)
    meanwhile.append(lambda: rounds.close(opened.round_id, LEAD))

    with pytest.raises(DmwError) as closed:
        await rounds.add_documents(opened.round_id, LEAD, [request], by_right=True)

    assert closed.value.details["reason"] == "reading_round_closed"
    assert await _items(knowledge, opened) == opened.items


def _rerun(opened: ReadingRound) -> RoundRerun:
    run = str(ThreadId.generate())
    return RoundRerun(item=1, reader=ADA_READER, staged_at=opened.opened_at, run=run)


async def test_a_change_keeps_the_rerun_recorded_meanwhile(
    knowledge: KnowledgeData,  # noqa: F811
    meanwhile: list[Callable[[], Awaitable[object]]],
) -> None:
    opened = await _two_documents(knowledge)
    records, rerun = knowledge.records.reading_rounds, _rerun(opened)
    meanwhile.append(lambda: records.add_rerun(opened.round_id, rerun))

    await knowledge.reading_rounds.change_people(
        opened.round_id, LEAD, [LEAD, CO_LEAD], [[BO_READER], [BO_READER]], by_right=True
    )

    now = await records.find(opened.round_id)
    assert now is not None
    assert (now.leads, now.reruns) == ((LEAD, CO_LEAD), (rerun,))


async def test_closing_keeps_who_was_named_and_what_was_rerun_meanwhile(
    knowledge: KnowledgeData,  # noqa: F811
    meanwhile: list[Callable[[], Awaitable[object]]],
) -> None:
    opened = await _two_documents(knowledge)
    rounds, records = knowledge.reading_rounds, knowledge.records.reading_rounds
    newcomer = str(UserId.generate())
    rerun = _rerun(opened)
    both = [[ADA_READER, newcomer], [BO_READER]]

    async def others() -> None:
        await rounds.change_people(opened.round_id, LEAD, [LEAD, CO_LEAD], both, by_right=True)
        await records.add_rerun(opened.round_id, rerun)

    meanwhile.append(others)
    await rounds.close(opened.round_id, LEAD)

    now = await records.find(opened.round_id)
    assert now is not None
    assert (now.state, now.leads, now.reruns) == (RoundState.CLOSED, (LEAD, CO_LEAD), (rerun,))
    assert [item.readers for item in now.items] == [(ADA_READER, newcomer), (BO_READER,)]
    listed = await rounds.of_person(fictional.PROJECT, newcomer)
    assert [each.round_id for each in listed] == [opened.round_id], "the round is in their list"


async def test_a_change_met_twice_is_refused_and_changes_nothing(
    knowledge: KnowledgeData,  # noqa: F811
    meanwhile: list[Callable[[], Awaitable[object]]],
) -> None:
    opened = await _two_documents(knowledge)
    rounds = knowledge.reading_rounds
    first, second, late = [await _another(knowledge, entry) for entry in (9, 11, 13)]

    async def add_first() -> None:
        await rounds.add_documents(opened.round_id, LEAD, [first], by_right=True)

    async def add_second() -> None:
        await rounds.add_documents(opened.round_id, LEAD, [second], by_right=True)

    # The list is taken from as each read ends, so the second waits for the retry's own read.
    async def then_wait_for_the_retry() -> None:
        await add_first()
        meanwhile.append(add_second)

    meanwhile.append(then_wait_for_the_retry)
    with pytest.raises(DmwError) as refused:
        await rounds.add_documents(opened.round_id, LEAD, [late], by_right=True)

    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    now = await _items(knowledge, opened)
    assert [item.sources for item in now[2:]] == [first.sources, second.sources]


async def test_a_verdict_on_its_way_as_the_document_is_taken_out_is_kept(
    knowledge: KnowledgeData,  # noqa: F811
    meanwhile: list[Callable[[], Awaitable[object]]],
) -> None:
    opened = await _two_documents(knowledge)
    rounds = knowledge.reading_rounds
    meanwhile.append(
        lambda: rounds.change_people(
            opened.round_id, LEAD, [LEAD], [[], [BO_READER]], by_right=True
        )
    )

    await rounds.judge(
        opened.round_id,
        ADA_READER,
        1,
        1,
        Verdict.REFUSE,
        classes=NO_TERMS,
        error_type="wrong_value",
        comment="A slip.",
    )

    rows = (await rounds.export(opened.round_id, LEAD, NO_TERMS)).statements
    assert [(row.annotator, row.verdict, row.comment) for row in rows if row.item == 1] == [
        (ADA_READER, "refuse", "A slip.")
    ]


async def test_comments_on_their_way_as_the_document_is_taken_out_are_kept(
    knowledge: KnowledgeData,  # noqa: F811
    meanwhile: list[Callable[[], Awaitable[object]]],
) -> None:
    opened = await _two_documents(knowledge)
    rounds = knowledge.reading_rounds
    out = [[], [BO_READER]]
    meanwhile.append(
        lambda: rounds.change_people(opened.round_id, LEAD, [LEAD], out, by_right=True)
    )
    missing = (MissingItem(quote="Ada", slot_type="person"),)

    await rounds.save_reading(opened.round_id, ADA_READER, 1, missing=missing, seconds_added=7)

    rows = (await rounds.export(opened.round_id, LEAD, NO_TERMS)).missing_items
    assert [(row.annotator, row.quote, row.seconds_on_document) for row in rows] == [
        (ADA_READER, "Ada", 7)
    ]
