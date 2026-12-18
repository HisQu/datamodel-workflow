"""Spec: reading rounds, a validation study's verdicts (Johannes, 9 Dec 15:57: "We need feedback
binary and types of errors and have this colelcted"; docs/sources/johannes-intent-2026-12-09.md).
Several annotators judge the same frozen statements. A verdict names the digest of the
statement judged, so a changed statement is a new item; a refusal names one of the round's
error types; verdicts and closing never move a result's curation state; the export has one
row per statement and annotator and one per missing item. MongoDB; fictional facts only."""

from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.data import (
    CurationState,
    InstanceDataFacts,
    ItemRequest,
    LabelChoice,
    MissingItem,
    ReadingUnit,
    RecordedEvidence,
    RecordedStatement,
    RoundOpening,
    UnitShapes,
    Verdict,
    open_data_module,
)
from dmw.data.knowledge.domain.reading_round_export import RESULT_ERASED
from dmw.data.knowledge.domain.reading_rounds import statement_digest
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.test_lineages import ADA, _first

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Mapping
    from pathlib import Path

    from dmw.data import ExtractionFacts, KnowledgeData, ReadingRound
    from dmw.kernel.persistence.ports import DatabaseConnection

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

LEAD: Final = str(UserId.generate())
ADA_READER: Final = str(UserId.generate())
BO_READER: Final = str(UserId.generate())
ERROR_TYPES: Final = LabelChoice(
    label_list=f"{ItemId.generate()}@{'a' * 40}", keys=("wrong_value", "other")
)
SLOT_TYPES: Final = LabelChoice(
    label_list=f"{ItemId.generate()}@{'b' * 40}", keys=("person", "date")
)


@dataclass(frozen=True, slots=True)
class _Classes:
    """The round's error types' ontology terms and the data model's class parents, as module B
    would give them."""

    terms: Mapping[str, frozenset[str]]
    parents: Mapping[str, tuple[str, ...]]
    shapes: UnitShapes = UnitShapes(frozenset(), frozenset(), frozenset())  # noqa: RUF009 - frozen

    async def label_terms(self, label_list: str) -> Mapping[str, frozenset[str]]:  # noqa: ARG002
        return self.terms

    async def class_parents(self, model: str) -> Mapping[str, tuple[str, ...]]:  # noqa: ARG002
        return self.parents

    async def unit_shapes(self, model: str) -> UnitShapes:  # noqa: ARG002
        return self.shapes


NO_TERMS: Final = _Classes(
    {key: frozenset() for key in ERROR_TYPES.keys},
    {},
    UnitShapes(frozenset({"http://example.invalid/fictional#name"}), frozenset(), frozenset()),
)
"""A list whose labels name no ontology terms: every error type applies everywhere; a view that
lays out each statement naming someone as a claim, as every fictional statement here does."""


@asynccontextmanager
async def opened_knowledge(
    tmp_path: Path,
) -> AsyncIterator[tuple[KnowledgeData, DatabaseConnection]]:
    """Module D on a disposable database, and its connection for what a test stores raw."""
    settings = mongo_test_settings(tmp_path)
    try:
        async with (
            open_mongo_database_connection(settings.mongo) as connection,
            open_data_module(
                settings.data, connection, now=lambda: datetime.now(UTC), store_directory=None
            ) as data,
        ):
            await data.knowledge.recover()
            yield data.knowledge, connection
    finally:
        release_test_database(settings)


@pytest_asyncio.fixture
async def knowledge(tmp_path: Path) -> AsyncIterator[KnowledgeData]:
    async with opened_knowledge(tmp_path) as (opened, _):
        yield opened


def _statement(name: str) -> RecordedStatement:
    return RecordedStatement(
        triples=(f'{ADA}"{name}" .',),
        evidence=(
            RecordedEvidence(segment=f"{fictional.DOCUMENT}#entry.1", start=0, end=3, quote="Ada"),
        ),
        note="",
    )


def _two_statements() -> ExtractionFacts:
    return _first().model_copy(
        update={
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION,
                entity_root=None,
                statements=(_statement("Ada"), _statement("Bea")),
            )
        }
    )


async def _opened(
    knowledge: KnowledgeData,
    facts: ExtractionFacts,
    *,
    document: str | None = None,
    second_part: ExtractionFacts | None = None,
    error_types: LabelChoice = ERROR_TYPES,
) -> ReadingRound:
    await knowledge.extractions.record(facts)
    sources: tuple[str, ...] = (str(facts.key),)
    if second_part is not None:
        await knowledge.extractions.record(second_part)
        sources = (*sources, str(second_part.key))
    return await knowledge.reading_rounds.open(
        fictional.PROJECT,
        LEAD,
        RoundOpening(
            title="Fictional round",
            annotators=(ADA_READER, BO_READER),
            items=(ItemRequest(sources, document, assembled=second_part is not None),),
            error_types=error_types,
            comment_required_for=("other",),
            slot_types=SLOT_TYPES,
            blind=True,
        ),
    )


async def test_a_round_refuses_vita_parts_that_the_regest_cannot_display_together(
    knowledge: KnowledgeData,
) -> None:
    """A vita is read under one data model, as required by the assembled regest view."""
    first = _two_statements()
    assert first.instance_data is not None
    version = f"{ItemId.generate()}@{'c' * 40}"
    other = first.instance_data.model_copy(update={"model": version})
    second = first.model_copy(update={"output_entry": 9, "instance_data": other})
    with pytest.raises(DmwError) as refused:
        await _opened(knowledge, first, document=fictional.DOCUMENT, second_part=second)
    assert refused.value.code is ErrorCode.REQUEST_VALIDATION_FAILED


async def test_a_round_counts_a_statement_shared_by_two_vita_parts_once(
    knowledge: KnowledgeData,
) -> None:
    """The unit of judgement is the assembled statement, even with two source results."""
    first = _two_statements()
    second = first.model_copy(update={"output_entry": 9})
    opened = await _opened(knowledge, first, document=fictional.DOCUMENT, second_part=second)
    rounds = knowledge.reading_rounds
    judged = await rounds.judge(
        opened.round_id,
        ADA_READER,
        1,
        2,
        Verdict.ACCEPT,
        classes=NO_TERMS,
        error_type=None,
        comment="",
    )
    overview = await rounds.view(opened.round_id, LEAD, NO_TERMS)
    claims = {ReadingUnit.CLAIM: 1}
    assert (overview.judged, overview.units) == (
        {1: {ADA_READER: claims}},
        {1: {ReadingUnit.CLAIM: 2}},
    )
    assert (await rounds.item(opened.round_id, ADA_READER, 1, NO_TERMS)).verdicts == (judged,)
    rows = (await rounds.export(opened.round_id, LEAD, NO_TERMS)).statements
    assert [(row.statement, row.verdict) for row in rows if row.annotator == ADA_READER] == [
        (1, ""),
        (2, "accept"),
    ]


async def test_a_regest_is_named_by_the_segment_its_run_read_and_a_vita_by_its_document(
    knowledge: KnowledgeData,
) -> None:
    """The round's documents are named as people read them, not by bare keys: a regest by its
    part of the document (the segment its result's Run was about), an assembled vita by its
    document (orchestrator, 14 Dec, for the validation workshop)."""
    regest = f"{fictional.DOCUMENT}#entry.1"
    facts = _two_statements()
    facts = facts.model_copy(
        update={"generation": facts.generation.model_copy(update={"subject": regest})}
    )
    regest_round = await _opened(knowledge, facts)
    vita_round = await _opened(
        knowledge,
        facts,
        document=fictional.DOCUMENT,
        second_part=facts.model_copy(update={"output_entry": 9}),
    )
    rounds = knowledge.reading_rounds

    assert (await rounds.view(regest_round.round_id, ADA_READER)).parts == {1: regest}
    assert (await rounds.view(vita_round.round_id, ADA_READER)).parts == {1: fictional.DOCUMENT}


async def test_a_round_judges_and_exports_only_statements_visible_on_its_document(
    knowledge: KnowledgeData,
) -> None:
    """A multi-document result keeps its original statement numbers in each regest."""
    other = f"{ItemId.generate()}@{'c' * 40}"
    elsewhere = RecordedEvidence(segment=f"{other}#entry.1", start=0, end=3, quote="Ada")
    hidden = _statement("Elsewhere").model_copy(update={"evidence": (elsewhere,)})
    visible = _statement("Here")
    shared = _statement("Both").model_copy(update={"evidence": (elsewhere, *visible.evidence)})
    facts = _first().model_copy(
        update={
            "documents": tuple(sorted((fictional.DOCUMENT, other))),
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION, statements=(hidden, visible, shared)
            ),
        }
    )
    opened = await _opened(knowledge, facts, document=fictional.DOCUMENT)
    rounds = knowledge.reading_rounds
    with pytest.raises(DmwError) as refused:
        await rounds.judge(
            opened.round_id,
            ADA_READER,
            1,
            1,
            Verdict.ACCEPT,
            classes=NO_TERMS,
            error_type=None,
            comment="",
        )
    assert refused.value.code is ErrorCode.INVALID_VALUE
    judged = await rounds.judge(
        opened.round_id,
        ADA_READER,
        1,
        3,
        Verdict.ACCEPT,
        classes=NO_TERMS,
        error_type=None,
        comment="",
    )
    assert judged.statement_digest == statement_digest(shared)
    # An older writer allowed a verdict on a statement absent from this document.
    await knowledge.records.reading_verdicts.store(
        judged.model_copy(update={"number": 1, "statement_digest": statement_digest(hidden)})
    )
    overview = await rounds.view(opened.round_id, LEAD, NO_TERMS)
    claims = {ReadingUnit.CLAIM: 1}
    assert (overview.judged, overview.units) == (
        {1: {ADA_READER: claims}},
        {1: {ReadingUnit.CLAIM: 2}},
    )
    assert (await rounds.view(opened.round_id, BO_READER)).judged == {}
    assert (await rounds.item(opened.round_id, ADA_READER, 1, NO_TERMS)).verdicts == (judged,)
    rows = (await rounds.export(opened.round_id, LEAD, NO_TERMS)).statements
    assert [(row.statement, row.annotator, row.verdict) for row in rows] == [
        (2, ADA_READER, ""),
        (2, BO_READER, ""),
        (3, ADA_READER, "accept"),
        (3, BO_READER, ""),
    ]


async def test_a_verdict_names_the_statement_judged_and_a_changed_statement_is_a_new_item(
    knowledge: KnowledgeData,
) -> None:
    facts = _two_statements()
    opened = await _opened(knowledge, facts)
    rounds = knowledge.reading_rounds
    assert facts.instance_data is not None
    first, second = facts.instance_data.statements

    judged = await rounds.judge(
        opened.round_id,
        ADA_READER,
        1,
        1,
        Verdict.ACCEPT,
        classes=NO_TERMS,
        error_type=None,
        comment="",
    )

    assert judged.statement_digest == statement_digest(first) != statement_digest(second)
    # A verdict given to the second statement as it read before: it is not this statement.
    earlier = judged.model_copy(update={"number": 2})
    await knowledge.records.reading_verdicts.store(earlier)
    judged_now = (await rounds.view(opened.round_id, ADA_READER, NO_TERMS)).judged
    assert judged_now == {1: {ADA_READER: {ReadingUnit.CLAIM: 1}}}
    seen = await rounds.item(opened.round_id, ADA_READER, 1, NO_TERMS)
    assert [verdict.number for verdict in seen.verdicts] == [1]
    rows = (await rounds.export(opened.round_id, LEAD, NO_TERMS)).statements
    assert [(row.statement, row.verdict) for row in rows if row.annotator == ADA_READER] == [
        (1, "accept"),
        (2, ""),
    ]


@pytest.mark.parametrize(
    ("verdict", "error_type", "comment"),
    [
        (Verdict.REFUSE, None, ""),
        (Verdict.REFUSE, "not_in_the_list", ""),
        (Verdict.REFUSE, "other", " "),
        (Verdict.ACCEPT, "wrong_value", ""),
        (Verdict.CANNOT_JUDGE, None, ""),
    ],
)
async def test_a_refusal_names_one_of_the_rounds_error_types(
    knowledge: KnowledgeData, verdict: Verdict, error_type: str | None, comment: str
) -> None:
    """A refusal needs a listed type; "other" (the lead's choice) and cannot-judge need a
    comment; only a refusal names a type."""
    opened = await _opened(knowledge, _two_statements())
    rounds = knowledge.reading_rounds

    with pytest.raises(DmwError) as refused:
        await rounds.judge(
            opened.round_id,
            ADA_READER,
            1,
            1,
            verdict,
            classes=NO_TERMS,
            error_type=error_type,
            comment=comment,
        )

    assert refused.value.code is ErrorCode.INVALID_VALUE
    listed = await rounds.judge(
        opened.round_id,
        ADA_READER,
        1,
        1,
        Verdict.REFUSE,
        classes=NO_TERMS,
        error_type="wrong_value",
        comment="",
    )
    assert listed.error_type == "wrong_value"


async def test_verdicts_and_closing_never_move_the_results_curation_state(
    knowledge: KnowledgeData,
) -> None:
    facts = _two_statements()
    opened = await _opened(knowledge, facts)
    rounds = knowledge.reading_rounds
    await rounds.judge(
        opened.round_id,
        ADA_READER,
        1,
        1,
        Verdict.REFUSE,
        classes=NO_TERMS,
        error_type="wrong_value",
        comment="",
    )
    await rounds.save_reading(opened.round_id, BO_READER, 1, missing=(), seconds_added=5)

    await rounds.close(opened.round_id, LEAD)

    record = await knowledge.extractions.view(facts.key)
    assert record.state is CurationState.PROPOSED
    assert record.decisions == ()
    with pytest.raises(DmwError) as late:
        await rounds.judge(
            opened.round_id,
            BO_READER,
            1,
            2,
            Verdict.ACCEPT,
            classes=NO_TERMS,
            error_type=None,
            comment="",
        )
    assert late.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION


async def test_the_export_has_a_row_per_statement_and_annotator_and_per_missing_item(
    knowledge: KnowledgeData,
) -> None:
    opened = await _opened(knowledge, _two_statements())
    rounds = knowledge.reading_rounds
    await rounds.judge(
        opened.round_id,
        ADA_READER,
        1,
        2,
        Verdict.CANNOT_JUDGE,
        classes=NO_TERMS,
        error_type=None,
        comment="Abbr.",
    )
    missing = (
        MissingItem(quote="de prov.", slot_type="date"),
        MissingItem(quote="Bea", slot_type="person"),
    )
    await rounds.save_reading(opened.round_id, ADA_READER, 1, missing=missing, seconds_added=30)
    await rounds.save_reading(opened.round_id, ADA_READER, 1, missing=missing, seconds_added=15)

    export = await rounds.export(opened.round_id, LEAD, NO_TERMS)

    assert [(row.statement, row.annotator, row.verdict) for row in export.statements] == [
        (1, ADA_READER, ""),
        (1, BO_READER, ""),
        (2, ADA_READER, "cannot_judge"),
        (2, BO_READER, ""),
    ]
    assert [
        (row.quote, row.slot_type, row.seconds_on_document) for row in export.missing_items
    ] == [
        ("de prov.", "date", 45),
        ("Bea", "person", 45),
    ]
    with pytest.raises(DmwError) as refused:
        await rounds.export(opened.round_id, ADA_READER, NO_TERMS)
    assert refused.value.code is ErrorCode.PERMISSION_DENIED


async def test_a_round_keeps_its_verdicts_when_a_result_it_reads_is_erased(
    knowledge: KnowledgeData,
) -> None:
    """Erasing is the owner's right and is not blocked; the round still opens and exports,
    the erased document's verdicts as rows marked as such (orchestrator, 9 Dec)."""
    facts = _two_statements()
    opened = await _opened(knowledge, facts)
    rounds = knowledge.reading_rounds
    await rounds.judge(
        opened.round_id,
        ADA_READER,
        1,
        2,
        Verdict.ACCEPT,
        classes=NO_TERMS,
        error_type=None,
        comment="",
    )

    await knowledge.result_erasure.erase(ProjectId.parse(fictional.PROJECT), [str(facts.key)])

    overview = await rounds.view(opened.round_id, LEAD, NO_TERMS)
    assert overview.erased == frozenset({1})
    # Nothing is left to count on it; its verdicts are the export's rows.
    assert (overview.judged, overview.units) == ({}, {})
    rows = (await rounds.export(opened.round_id, LEAD, NO_TERMS)).statements
    assert [(row.statement, row.annotator, row.verdict, row.document_state) for row in rows] == [
        (2, ADA_READER, "accept", RESULT_ERASED)
    ]
