"""A reading round's export: the rows the agreement statistics read, outside DMW, one per
statement and annotator and one per missing item a reader wrote (`reading_rounds.py`)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.data.knowledge.domain.reading_rounds import current_verdicts, rerun_of
from dmw.data.knowledge.domain.reading_units import statement_triples
from dmw.kernel.rdf_vocabularies import RDF_TYPE

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.data.knowledge.domain.facts import RecordedStatement
    from dmw.data.knowledge.domain.reading_rounds import (
        DocumentReading,
        ReadingRound,
        StagedReading,
        StatementVerdict,
    )
    from dmw.kernel.refs import VersionRef


RESULT_ERASED: Final = "result erased"
"""A row's `document_state` once a result the document read was erased: its verdicts stay."""
READER_REMOVED: Final = "removed"
"""A row's `reader_state` once a lead took its reader off the document: what they gave stays,
as given, and they count in no grid of the document's readers."""


@dataclass(frozen=True, slots=True)
class StatementRow:
    """One row per statement and annotator; an unjudged statement has an empty verdict."""

    round_id: str
    item: int
    document: str
    sources: str
    document_state: str
    """Empty, or `RESULT_ERASED`: then only the verdicts given are rows, as given."""
    statement: int
    statement_digest: str
    unit: str
    """What the reader judged: an entity, a mention or a claim (`ReadingUnit`)."""
    part: str
    """Empty for the statement; else the IRI of the mention it holds that was judged."""
    part_kind: str
    """The part's classes as the statement types it, space-separated; empty for the statement."""
    annotator: str
    reader_state: str
    """Empty, or `READER_REMOVED`: then only the verdicts the reader gave are rows."""
    verdict: str
    error_type: str
    comment: str
    at: str
    seconds_on_document: int
    builds_on: str
    """The numbers of the statements whose cards this one builds on, space-separated."""
    passages: int
    """The passages of the document marked as saying it."""


@dataclass(frozen=True, slots=True)
class RoundStatement:
    """A statement of an item as the export reads it: its digest; the individuals its triples
    name, as subject or object, and those it types, which makes it their card; and its marked
    passages on the document."""

    digest: str
    names: frozenset[str]
    types: frozenset[str]
    passages: int
    kinds: Mapping[str, frozenset[str]]
    """By individual it types, its classes there."""
    unit: str
    """What a reader judges it as (`ReadingUnit`); empty for a statement not judged on its own."""


def round_statement(
    statement: RecordedStatement, digest: str, document: VersionRef, unit: str
) -> RoundStatement:
    """A statement as the export reads it (`RoundStatement`), from its recorded triples."""
    names: set[str] = set()
    kinds: dict[str, set[str]] = {}
    for subject, predicate, value in statement_triples(statement):
        names.add(subject)
        if predicate == RDF_TYPE.value and value is not None:
            kinds.setdefault(subject, set()).add(value)
        elif value is not None:
            names.add(value)
    return RoundStatement(
        digest,
        frozenset(names),
        frozenset(kinds),
        len(statement.evidence_on(document)),
        {individual: frozenset(classes) for individual, classes in kinds.items()},
        unit,
    )


def builds_on(units: Mapping[int, RoundStatement]) -> dict[int, tuple[int, ...]]:
    """By statement, the others whose cards it builds on: those that type an individual it names
    without typing it itself (a claim naming a person builds on the person's card; a date said of
    a petition, on the card that introduces the petition). The analysis computes from these what
    follows from an error marked at its own unit (the owner, 14 Dec 11:40); nothing is stored."""
    cards: dict[str, list[int]] = {}
    for number, unit in units.items():
        for individual in unit.types:
            cards.setdefault(individual, []).append(number)
    return {
        number: tuple(
            sorted(
                {
                    card
                    for individual in unit.names - unit.types
                    for card in cards.get(individual, ())
                    if card != number
                }
            )
        )
        for number, unit in units.items()
    }


@dataclass(frozen=True, slots=True)
class MissingItemRow:
    round_id: str
    item: int
    document: str
    document_state: str
    annotator: str
    reader_state: str
    description: str
    quote: str
    slot_type: str
    seconds_on_document: int
    staged_at: str
    """When the reader sent their items to the lead; empty while unsent."""
    rerun: str
    """The Run the lead reran these items in, if taken. An item edited after the rerun still
    names it."""


@dataclass(frozen=True, slots=True)
class RoundExport:
    statements: tuple[StatementRow, ...]
    missing_items: tuple[MissingItemRow, ...]


def round_export(  # noqa: PLR0913, PLR0917 - the round and each kind of its records
    reading_round: ReadingRound,
    statements: Mapping[int, Mapping[int, RoundStatement]],
    erased: frozenset[int],
    verdicts: Sequence[StatementVerdict],
    readings: Sequence[DocumentReading],
    staged: Sequence[StagedReading],
) -> RoundExport:
    """The rows the agreement statistics read, outside DMW: each item's readers against each of
    its units (`reading_units`), each verdict on a mention an entity's statement holds, and
    every missing item. A mention no one judged has no row. An item whose result was erased has
    no statements left to count, and a reader taken off an item no grid there: their verdicts
    are rows as given, marked. Annotators by account ID only."""
    digests = {
        index: {number: statement.digest for number, statement in numbered.items()}
        for index, numbered in statements.items()
    }
    kept = current_verdicts(verdicts, digests)
    judged = {(v.item, v.number, v.annotator): v for v in kept if v.part is None}
    built = {index: builds_on(numbered) for index, numbered in statements.items()}
    seconds = {(reading.item, reading.annotator): reading.seconds for reading in readings}
    sent = {(s.item, s.annotator): s for s in staged}
    state = {
        index: RESULT_ERASED if index in erased else ""
        for index in range(1, len(reading_round.items) + 1)
    }

    def removed(item: int, annotator: str) -> bool:
        return annotator not in reading_round.items[item - 1].readers

    cells = [
        (index, number, digest, annotator, judged.get((index, number, annotator)))
        for index, item in enumerate(reading_round.items, start=1)
        for number, digest in digests.get(index, {}).items()
        if statements[index][number].unit
        for annotator in item.readers
    ] + [
        (v.item, v.number, v.statement_digest, v.annotator, v)
        for v in sorted(verdicts, key=lambda v: (v.item, v.number, v.annotator))
        if v.item in erased or (v in kept and (v.part is not None or removed(v.item, v.annotator)))
    ]
    rows = tuple(
        StatementRow(
            round_id=reading_round.round_id,
            item=index,
            document=reading_round.items[index - 1].document,
            sources=" ".join(reading_round.items[index - 1].sources),
            document_state=state[index],
            statement=number,
            statement_digest=digest,
            unit="mention" if verdict and verdict.part else said.unit,
            part="" if verdict is None else verdict.part or "",
            part_kind=_part_kind(said, verdict),
            annotator=annotator,
            reader_state=READER_REMOVED if removed(index, annotator) else "",
            verdict="" if verdict is None else verdict.verdict.value,
            error_type="" if verdict is None else verdict.error_type or "",
            comment="" if verdict is None else verdict.comment,
            at="" if verdict is None else verdict.at.isoformat(),
            seconds_on_document=seconds.get((index, annotator), 0),
            builds_on=" ".join(str(card) for card in built.get(index, {}).get(number, ())),
            passages=said.passages,
        )
        for index, number, digest, annotator, verdict in sorted(cells, key=lambda cell: cell[:2])
        for said in (statements.get(index, {}).get(number, _GONE),)
    )
    missing = tuple(
        MissingItemRow(
            round_id=reading_round.round_id,
            item=reading.item,
            document=reading_round.items[reading.item - 1].document,
            document_state=state[reading.item],
            annotator=reading.annotator,
            reader_state=READER_REMOVED if removed(reading.item, reading.annotator) else "",
            description=entry.description,
            quote=entry.quote,
            slot_type=entry.slot_type,
            seconds_on_document=reading.seconds,
            staged_at=_staged_at(sent.get((reading.item, reading.annotator))),
            rerun=_run(reading_round, sent.get((reading.item, reading.annotator))),
        )
        for reading in sorted(readings, key=lambda reading: (reading.item, reading.annotator))
        if reading.item in state  # else of a document added after `reading_round` was read
        for entry in reading.missing
    )
    return RoundExport(statements=rows, missing_items=missing)


def _part_kind(statement: RoundStatement, verdict: StatementVerdict | None) -> str:
    part = None if verdict is None else verdict.part
    return "" if part is None else " ".join(sorted(statement.kinds.get(part, ())))


_GONE: Final = RoundStatement("", frozenset(), frozenset(), 0, {}, "")
"""What an erased result's statement reads as: nothing left."""


def _staged_at(staged: StagedReading | None) -> str:
    return "" if staged is None else staged.staged_at.isoformat()


def _run(reading_round: ReadingRound, staged: StagedReading | None) -> str:
    rerun = None if staged is None else rerun_of(reading_round, staged)
    return "" if rerun is None else rerun.run
