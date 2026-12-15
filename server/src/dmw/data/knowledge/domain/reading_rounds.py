"""Reading rounds: several people judge the same frozen statements, statement by statement,
each blind to the others until the round's lead closes it (a validation study).

A round names exact results, or a vita assembled from its parts' results (W-14), as the
regest view serves them, and two of the project's label lists: the error types a refusal
names and the slot types a missing item names. Verdicts are the readers' own records beside
the results: they never move a result's curation state and enter no graph.

The pattern is change-set review marks' (`dmw.content.reviews.marks`, CU-5): one record per
subject, person and unit, carrying the unit's digest; it counts while the digest is the
unit's. Here the unit is a statement and its digest that of its recorded facts, so a changed
statement is a new item, unjudged. Built provisionally, awaiting acceptance.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum, unique
from typing import TYPE_CHECKING, Annotated, Final, Self, final

from pydantic import Field, StringConstraints, model_validator

from dmw.data.knowledge.domain.values import KnowledgeModel, ShortText
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TypedIdentifier
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.kernel.reference_texts import (
    ProjectIdText,
    ResultKeyText,
    UserIdText,
    VersionRefText,
    parsed_by,
)
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from dmw.data.knowledge.domain.facts import RecordedStatement

MAXIMUM_ROUND_ITEMS: Final = 500
MAXIMUM_MISSING_ITEMS: Final = 200
LabelKey = Annotated[str, StringConstraints(min_length=1, max_length=200)]
Comment = Annotated[str, StringConstraints(max_length=4000)]


@final
class ReadingRoundId(TypedIdentifier):
    __slots__ = ()


ReadingRoundIdText = Annotated[str, parsed_by(ReadingRoundId.parse)]


@unique
class RoundState(StrEnum):
    OPEN = "open"
    CLOSED = "closed"


@unique
class RoundEvent(StrEnum):
    CLOSE = "close"


ROUND_STATE_MACHINE: Final = StateMachine(
    name="reading_round",
    transitions=[Transition(RoundState.OPEN, RoundEvent.CLOSE, RoundState.CLOSED)],
)


@unique
class Verdict(StrEnum):
    ACCEPT = "accept"
    REFUSE = "refuse"
    CANNOT_JUDGE = "cannot_judge"
    """A missing value, not a forced guess."""


class LabelChoice(KnowledgeModel):
    """A project label list at one exact version, and its label keys there. A version never
    changes, so the keys are what the list says, kept so a verdict is checked without it."""

    label_list: VersionRefText
    keys: Annotated[tuple[LabelKey, ...], Field(min_length=1)]


class RoundItem(KnowledgeModel):
    """One document to read: one result's statements, or a vita assembled from its parts'
    results, as the regest view serves them."""

    document: VersionRefText
    sources: Annotated[tuple[ResultKeyText, ...], Field(min_length=1, max_length=100)]
    assembled: bool = False

    @model_validator(mode="after")
    def _one_source_unless_assembled(self) -> Self:
        if not self.assembled and len(self.sources) != 1:
            message = "a document that is not an assembled vita reads one result"
            raise ValueError(message)
        return self


class ReadingRound(KnowledgeModel):
    round_id: ReadingRoundIdText
    project_id: ProjectIdText
    title: ShortText
    lead: UserIdText
    """Who opened it: reads every verdict, closes it and exports it."""
    annotators: Annotated[tuple[UserIdText, ...], Field(min_length=1, max_length=100)]
    items: Annotated[tuple[RoundItem, ...], Field(min_length=1, max_length=MAXIMUM_ROUND_ITEMS)]
    """Numbered from 1 in this order."""
    error_types: LabelChoice
    comment_required_for: tuple[LabelKey, ...] = ()
    """The error types whose refusal needs a comment ("other", in the project's words)."""
    slot_types: LabelChoice
    blind: bool
    """Annotators see only their own verdicts until it closes; the round's own choice,
    default on (provisional: a project-wide rule is not built)."""
    state: RoundState
    opened_at: datetime
    closed_at: datetime | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if len(set(self.annotators)) != len(self.annotators):
            message = "an annotator is named once"
            raise ValueError(message)
        if self.lead in self.annotators:
            message = "the lead reads every verdict, so the lead is no blind annotator"
            raise ValueError(message)
        if not set(self.comment_required_for) <= set(self.error_types.keys):
            message = "only the round's error types can ask for a comment"
            raise ValueError(message)
        return self


class StatementVerdict(KnowledgeModel):
    """One annotator's verdict on one statement of one round item; the newest replaces it."""

    round_id: ReadingRoundIdText
    annotator: UserIdText
    item: Annotated[int, Field(ge=1)]
    number: Annotated[int, Field(ge=1)]
    statement_digest: str
    """Of the statement judged (`statement_digest`); the server computes it."""
    verdict: Verdict
    error_type: LabelKey | None
    comment: Comment
    at: datetime
    part: str | None = None
    """The node inside the statement the verdict is about, by IRI: one its project's view lays
    out as evidence, such as a mention or an attestation; `None` for the statement as a whole.
    A part is never judged right or "cannot judge": a refusal reports an error on it, which an
    acceptance withdraws (the owner, 14 Dec: errors "spezifisch ausgezeichnet")."""


class MissingItem(KnowledgeModel):
    """Something the text says that no statement covers: its words and a slot type."""

    quote: Annotated[str, StringConstraints(min_length=1, max_length=2000)]
    slot_type: LabelKey


class DocumentReading(KnowledgeModel):
    """One annotator's reading of one round item as a whole."""

    round_id: ReadingRoundIdText
    annotator: UserIdText
    item: Annotated[int, Field(ge=1)]
    missing: Annotated[tuple[MissingItem, ...], Field(max_length=MAXIMUM_MISSING_ITEMS)]
    seconds: Annotated[int, Field(ge=0)]
    """Time the document was shown to them, added up by the web app."""
    at: datetime


def statement_digest(statement: RecordedStatement) -> str:
    """The digest of what a statement says, its evidence and note included."""
    return jcs_digest(statement.model_dump(mode="json"))


@unique
class Visibility(StrEnum):
    ALL = "all"
    OWN = "own"
    NONE = "none"


def visibility(reading_round: ReadingRound, person: str) -> Visibility:
    """Whose verdicts `person` reads: the lead every annotator's; an annotator their own
    while a blind round is open, then everyone's; anyone else none (the round is unknown)."""
    if person == reading_round.lead:
        return Visibility.ALL
    if person not in reading_round.annotators:
        return Visibility.NONE
    if reading_round.blind and reading_round.state is RoundState.OPEN:
        return Visibility.OWN
    return Visibility.ALL


def round_not_found(round_id: str) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No reading round has this ID.",
        details={"resource_kind": "reading_round", "reading_round": round_id},
    )


def check_writable(reading_round: ReadingRound, annotator: str, item: int) -> RoundItem:
    """The item an annotator writes about, if the round is open and theirs to read in."""
    if annotator not in reading_round.annotators:
        if annotator == reading_round.lead:
            raise DmwError(ErrorCode.PERMISSION_DENIED, "The lead does not judge in the round.")
        raise round_not_found(reading_round.round_id)
    if reading_round.state is not RoundState.OPEN:
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "The round is closed.",
            details={
                "state_machine": ROUND_STATE_MACHINE.name,
                "state": reading_round.state,
                "reason": "reading_round_closed",
            },
        )
    if not 1 <= item <= len(reading_round.items):
        raise DmwError(ErrorCode.INVALID_VALUE, "The round has no such document.")
    return reading_round.items[item - 1]


ERROR_TYPE_NOT_APPLICABLE: Final = "error_type_not_applicable"
"""The reason a refusal is refused whose error type does not apply to its statement."""


def applying_error_types(
    terms: Mapping[str, frozenset[str]], classes: frozenset[str]
) -> tuple[str, ...]:
    """The error types that apply to a statement whose units are of `classes`: an error type
    whose label names no ontology terms applies to every statement; any other where one of its
    terms is among `classes` (the owner, 14 Dec: "each error class can only be at their attached
    ones, and we have one other that always works"). In the list's order."""
    return tuple(key for key, named in terms.items() if not named or named & classes)


def part_error_types(
    terms: Mapping[str, frozenset[str]], classes: frozenset[str]
) -> tuple[str, ...]:
    """The error types a reader may report on a part of a statement of `classes`: only those
    attached to one of them; one attached to nothing stays with the statement."""
    return tuple(key for key, named in terms.items() if named & classes)


def check_verdict(
    reading_round: ReadingRound, verdict: StatementVerdict, applying: Collection[str]
) -> None:
    """A refusal names one of the round's error types that applies to the statement, the others
    none; a comment is needed to say why one cannot judge, and for an error type that asks for
    one."""
    refused = verdict.verdict is Verdict.REFUSE
    if verdict.part is not None and verdict.verdict is Verdict.CANNOT_JUDGE:
        raise DmwError(ErrorCode.INVALID_VALUE, "An error is reported on a part, or withdrawn.")
    if refused and verdict.error_type not in reading_round.error_types.keys:
        raise DmwError(ErrorCode.INVALID_VALUE, "A refusal names one of the round's error types.")
    if refused and verdict.error_type not in applying:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "This error type does not apply to this kind of statement.",
            details={"reason": ERROR_TYPE_NOT_APPLICABLE, "error_type": verdict.error_type},
        )
    if not refused and verdict.error_type is not None:
        raise DmwError(ErrorCode.INVALID_VALUE, "Only a refusal names an error type.")
    needs_comment = verdict.verdict is Verdict.CANNOT_JUDGE or (
        refused and verdict.error_type in reading_round.comment_required_for
    )
    if needs_comment and not verdict.comment.strip():
        raise DmwError(ErrorCode.INVALID_VALUE, "This verdict needs a comment.")


def check_missing(reading_round: ReadingRound, missing: Sequence[MissingItem]) -> None:
    if any(item.slot_type not in reading_round.slot_types.keys for item in missing):
        raise DmwError(ErrorCode.INVALID_VALUE, "A missing item names one of the slot types.")


def closed(reading_round: ReadingRound, person: str, at: datetime) -> ReadingRound:
    if person != reading_round.lead:
        raise DmwError(ErrorCode.PERMISSION_DENIED, "Only the round's lead closes it.")
    state = ROUND_STATE_MACHINE.apply(reading_round.state, RoundEvent.CLOSE)
    return reading_round.model_copy(update={"state": state, "closed_at": at})


def current_verdicts(
    verdicts: Sequence[StatementVerdict],
    digests: Mapping[int, Mapping[int, str]],
    erased: frozenset[int] = frozenset(),
) -> list[StatementVerdict]:
    """Keep matching statements and the last known verdicts of explicitly erased items."""
    return [
        verdict
        for verdict in verdicts
        if verdict.item in erased
        or digests.get(verdict.item, {}).get(verdict.number) == verdict.statement_digest
    ]


def judged_by(verdicts: Sequence[StatementVerdict]) -> dict[int, dict[str, int]]:
    """By item, the statements each annotator judged; "cannot judge" counts, as their verdict."""
    judged: dict[int, dict[str, int]] = {}
    for verdict in verdicts:
        if verdict.part is not None:
            continue
        counts = judged.setdefault(verdict.item, {})
        counts[verdict.annotator] = counts.get(verdict.annotator, 0) + 1
    return judged


RESULT_ERASED: Final = "result erased"
"""A row's `document_state` once a result the document read was erased: its verdicts stay."""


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
    part: str
    """Empty for the statement; else the IRI of the part an error was reported on."""
    part_kind: str
    """The part's classes as the statement types it, space-separated; empty for the statement."""
    annotator: str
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
    quote: str
    slot_type: str
    seconds_on_document: int


@dataclass(frozen=True, slots=True)
class RoundExport:
    statements: tuple[StatementRow, ...]
    missing_items: tuple[MissingItemRow, ...]


def round_export(
    reading_round: ReadingRound,
    statements: Mapping[int, Mapping[int, RoundStatement]],
    erased: frozenset[int],
    verdicts: Sequence[StatementVerdict],
    readings: Sequence[DocumentReading],
) -> RoundExport:
    """The rows the agreement statistics read, outside DMW: every annotator against every
    statement of every item, each error reported on a part of one, and every missing item. A
    part no one reported an error on has no row: an unreported part counts as no error found
    there by that reader. An item whose result was erased has no statements left to count: its
    verdicts are rows as given, marked. Annotators by account ID only."""
    digests = {
        index: {number: statement.digest for number, statement in numbered.items()}
        for index, numbered in statements.items()
    }
    kept = current_verdicts(verdicts, digests)
    judged = {(v.item, v.number, v.annotator): v for v in kept if v.part is None}
    built = {index: builds_on(numbered) for index, numbered in statements.items()}
    seconds = {(reading.item, reading.annotator): reading.seconds for reading in readings}
    state = {
        index: RESULT_ERASED if index in erased else ""
        for index in range(1, len(reading_round.items) + 1)
    }
    cells = [
        (index, number, digest, annotator, judged.get((index, number, annotator)))
        for index in range(1, len(reading_round.items) + 1)
        for number, digest in digests.get(index, {}).items()
        for annotator in reading_round.annotators
    ] + [
        (v.item, v.number, v.statement_digest, v.annotator, v)
        for v in sorted(verdicts, key=lambda v: (v.item, v.number, v.annotator))
        if v.item in erased or (v.part is not None and v in kept and v.verdict is Verdict.REFUSE)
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
            part="" if verdict is None else verdict.part or "",
            part_kind=_part_kind(statements, index, number, verdict),
            annotator=annotator,
            verdict="" if verdict is None else verdict.verdict.value,
            error_type="" if verdict is None else verdict.error_type or "",
            comment="" if verdict is None else verdict.comment,
            at="" if verdict is None else verdict.at.isoformat(),
            seconds_on_document=seconds.get((index, annotator), 0),
            builds_on=" ".join(str(card) for card in built.get(index, {}).get(number, ())),
            passages=_passages(statements, index, number),
        )
        for index, number, digest, annotator, verdict in sorted(cells, key=lambda cell: cell[:2])
    )
    missing = tuple(
        MissingItemRow(
            round_id=reading_round.round_id,
            item=reading.item,
            document=reading_round.items[reading.item - 1].document,
            document_state=state[reading.item],
            annotator=reading.annotator,
            quote=entry.quote,
            slot_type=entry.slot_type,
            seconds_on_document=reading.seconds,
        )
        for reading in sorted(readings, key=lambda reading: (reading.item, reading.annotator))
        for entry in reading.missing
    )
    return RoundExport(statements=rows, missing_items=missing)


def _part_kind(
    statements: Mapping[int, Mapping[int, RoundStatement]],
    item: int,
    number: int,
    verdict: StatementVerdict | None,
) -> str:
    statement = statements.get(item, {}).get(number)
    if verdict is None or verdict.part is None or statement is None:
        return ""
    return " ".join(sorted(statement.kinds.get(verdict.part, ())))


def _passages(
    statements: Mapping[int, Mapping[int, RoundStatement]], item: int, number: int
) -> int:
    statement = statements.get(item, {}).get(number)
    return 0 if statement is None else statement.passages
