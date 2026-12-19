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

from datetime import datetime
from enum import StrEnum, unique
from typing import TYPE_CHECKING, Annotated, Final, Self, final

from pydantic import Field, StringConstraints, ValidationError, model_validator

from dmw.data.knowledge.domain.values import KnowledgeModel, ShortText
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TypedIdentifier
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.kernel.reference_texts import (
    ProjectIdText,
    ResultKeyText,
    ThreadIdText,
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
    DELETED = "deleted"
    """Gone for everyone; the record stays as the deletion's provenance (who, when)."""


@unique
class RoundEvent(StrEnum):
    CLOSE = "close"
    DELETE = "delete"


ROUND_STATE_MACHINE: Final = StateMachine(
    name="reading_round",
    transitions=[
        Transition(RoundState.OPEN, RoundEvent.CLOSE, RoundState.CLOSED),
        Transition(RoundState.OPEN, RoundEvent.DELETE, RoundState.DELETED),
        Transition(RoundState.CLOSED, RoundEvent.DELETE, RoundState.DELETED),
    ],
)
MAXIMUM_LEADS: Final = 20
MAXIMUM_READERS: Final = 100
People = Annotated[tuple[UserIdText, ...], Field(min_length=1, max_length=MAXIMUM_READERS)]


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
    readers: People
    """Who reads it (the owner, 18 Dec: "Add also the flexibility features"): several readers
    of one document give its agreement. A reader taken off it keeps their verdicts in the
    round's record; they then read it no more."""

    @model_validator(mode="after")
    def _one_source_unless_assembled(self) -> Self:
        if not self.assembled and len(self.sources) != 1:
            message = "a document that is not an assembled vita reads one result"
            raise ValueError(message)
        if len(set(self.readers)) != len(self.readers):
            message = "a reader is named once for a document"
            raise ValueError(message)
        return self


class ReadingRound(KnowledgeModel):
    round_id: ReadingRoundIdText
    project_id: ProjectIdText
    title: ShortText
    leads: Annotated[tuple[UserIdText, ...], Field(min_length=1, max_length=MAXIMUM_LEADS)]
    """Who opened it, and whom a lead added: each reads every verdict, changes who reads,
    closes, exports and deletes it."""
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
    deleted: RoundDeletion | None = Field(default=None, exclude_if=lambda value: value is None)
    reruns: tuple[RoundRerun, ...] = Field(default=(), exclude_if=lambda value: not value)
    """The leads' reruns, in the order started."""

    @property
    def annotators(self) -> tuple[str, ...]:
        """Everyone who reads a document of it now, in the order first named."""
        return tuple(dict.fromkeys(reader for item in self.items for reader in item.readers))

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if len(set(self.leads)) != len(self.leads):
            message = "a lead is named once"
            raise ValueError(message)
        if set(self.leads) & set(self.annotators):
            message = "a lead reads every verdict, so a lead is no blind reader"
            raise ValueError(message)
        if not set(self.comment_required_for) <= set(self.error_types.keys):
            message = "only the round's error types can ask for a comment"
            raise ValueError(message)
        if any(r.item > len(self.items) for r in self.reruns):
            message = "a rerun takes one of the round's items"
            raise ValueError(message)
        return self


class RoundDeletion(KnowledgeModel):
    """Who deleted the round, and when: the record of it that stays."""

    by: UserIdText
    at: datetime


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
    """A mention an entity's own statement holds, by IRI (`reading_units`), judged on its own;
    `None` for the statement as a whole. A mention is right or wrong, never "cannot judge" (the
    owner, 15 Dec: "both can be marked individually as false correct")."""


class TextPlace(KnowledgeModel):
    """Where marked words lie in the round item's document version: code points of its whole
    text, as annotations are anchored."""

    start: Annotated[int, Field(ge=0)]
    end: Annotated[int, Field(ge=1)]

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.end <= self.start:
            message = "a text place ends after it starts"
            raise ValueError(message)
        return self


class MissingItem(KnowledgeModel):
    """Something wrong or missing in the result, as one reader found it: a comment on the text
    (the owner, 15 Dec: "Every comment that one makes on the text, wherethey mark
    unvollständigkeits or vollständigkeits errors these need to be possible to be marked where
    they belong"): what they say of it, the words it is about and where they lie, and its kind
    among the round's slot types; the words or the description, or both. A general comment
    marks no words."""

    quote: Annotated[str, StringConstraints(max_length=2000)] = ""
    place: TextPlace | None = Field(default=None, exclude_if=lambda value: value is None)
    """`None` for words taken over without their place, or for a general comment."""
    description: Annotated[str, StringConstraints(max_length=2000)] = Field(
        default="", exclude_if=lambda value: not value
    )
    slot_type: LabelKey

    @model_validator(mode="after")
    def _said(self) -> Self:
        if not (self.quote.strip() or self.description.strip()):
            message = "a missing item quotes the text or describes what is missing"
            raise ValueError(message)
        if self.place is not None and not self.quote:
            message = "a missing item that marks a place quotes its words"
            raise ValueError(message)
        return self


class DocumentReading(KnowledgeModel):
    """One annotator's reading of one round item as a whole."""

    round_id: ReadingRoundIdText
    annotator: UserIdText
    item: Annotated[int, Field(ge=1)]
    missing: Annotated[tuple[MissingItem, ...], Field(max_length=MAXIMUM_MISSING_ITEMS)]
    seconds: Annotated[int, Field(ge=0)]
    """Time the document was shown to them, added up by the web app."""
    at: datetime


class StagedReading(KnowledgeModel):
    """A reader sent their missing items of one round item to the lead, for DMW to rerun with:
    staged, reaching no agent, until the lead takes it (`RoundRerun`). The items stay in the
    reader's reading; this says only when they were sent (the owner, 15 Dec: "They send a
    message to the text field, that gets staged")."""

    round_id: ReadingRoundIdText
    annotator: UserIdText
    item: Annotated[int, Field(ge=1)]
    staged_at: datetime


class RoundRerun(KnowledgeModel):
    """A rerun the lead started with one reader's staged items: the fork of the Run that made
    the item's result, its first message those items (the owner, 15 Dec: "the admins will rerun
    the one that the reader sends")."""

    item: Annotated[int, Field(ge=1)]
    reader: UserIdText
    staged_at: datetime
    """The staged items it took (`StagedReading.staged_at`)."""
    run: ThreadIdText


def rerun_of(reading_round: ReadingRound, staged: StagedReading) -> RoundRerun | None:
    """The lead's rerun that took these staged items; none while they wait. Sent again after a
    rerun, they wait anew."""
    return next(
        (
            rerun
            for rerun in reading_round.reruns
            if (rerun.item, rerun.reader, rerun.staged_at)
            == (staged.item, staged.annotator, staged.staged_at)
        ),
        None,
    )


def statement_digest(statement: RecordedStatement) -> str:
    """The digest of what a statement says, its evidence and note included."""
    return jcs_digest(statement.model_dump(mode="json"))


@unique
class Visibility(StrEnum):
    ALL = "all"
    OWN = "own"
    NONE = "none"


def visibility(reading_round: ReadingRound, person: str) -> Visibility:
    """Whose verdicts `person` reads: a lead every annotator's; an annotator their own
    while a blind round is open, then everyone's; anyone else none (the round is unknown),
    and no one once it is deleted."""
    if reading_round.state is RoundState.DELETED:
        return Visibility.NONE
    if person in reading_round.leads:
        return Visibility.ALL
    if person not in reading_round.annotators:
        return Visibility.NONE
    if reading_round.blind and reading_round.state is RoundState.OPEN:
        return Visibility.OWN
    return Visibility.ALL


def readable_item(reading_round: ReadingRound, person: str, item: int) -> RoundItem:
    """The item `person` opens: a lead any, a reader one they read; else it is not found."""
    if not 1 <= item <= len(reading_round.items):
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "The round has no such document.")
    selected = reading_round.items[item - 1]
    if person not in reading_round.leads and person not in selected.readers:
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "The round has no such document.")
    return selected


def round_not_found(round_id: str) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No reading round has this ID.",
        details={"resource_kind": "reading_round", "reading_round": round_id},
    )


def check_writable(reading_round: ReadingRound, annotator: str, item: int) -> RoundItem:
    """The item an annotator writes about, if the round is open and it is theirs to read."""
    if visibility(reading_round, annotator) is Visibility.NONE:
        raise round_not_found(reading_round.round_id)
    if annotator in reading_round.leads:
        raise DmwError(ErrorCode.PERMISSION_DENIED, "A lead does not judge in the round.")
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
    return readable_item(reading_round, annotator, item)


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
        raise DmwError(ErrorCode.INVALID_VALUE, "A mention is judged right or wrong.")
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


def check_lead(reading_round: ReadingRound, person: str) -> None:
    if person not in reading_round.leads:
        raise DmwError(ErrorCode.PERMISSION_DENIED, "Only a lead of the round does this.")


def closed(reading_round: ReadingRound, person: str, at: datetime) -> ReadingRound:
    check_lead(reading_round, person)
    state = ROUND_STATE_MACHINE.apply(reading_round.state, RoundEvent.CLOSE)
    return reading_round.model_copy(update={"state": state, "closed_at": at})


DOCUMENT_WITHOUT_READER: Final = "document_without_reader"
"""The reason a change is refused that leaves a document of the round with no reader."""
ROUND_JUDGED: Final = "reading_round_judged"
"""The reason a round holding a verdict or a comment is not deleted: it is closed instead."""


def deleted(
    reading_round: ReadingRound, person: str, at: datetime, *, judged: bool
) -> ReadingRound:
    """The round deleted by a lead, if it holds no verdict and no comment (the owner, 18 Dec:
    "Can we just completely delete the closed failed rounds"); judgements are never lost."""
    check_lead(reading_round, person)
    if judged:
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "The round holds verdicts or comments: close it instead.",
            details={"state_machine": ROUND_STATE_MACHINE.name, "reason": ROUND_JUDGED},
        )
    state = ROUND_STATE_MACHINE.apply(reading_round.state, RoundEvent.DELETE)
    return reading_round.model_copy(
        update={"state": state, "deleted": RoundDeletion(by=person, at=at)}
    )


def with_people(
    reading_round: ReadingRound,
    person: str,
    leads: Sequence[str],
    readers: Sequence[Sequence[str]],
) -> ReadingRound:
    """The round with these leads and, by item in order, these readers, as a lead sets them.
    Readers change only while it is open; leads also after, so a closed round can change
    hands. A rule broken is `invalid_value`, with why."""
    check_lead(reading_round, person)
    if reading_round.state is RoundState.DELETED:
        raise round_not_found(reading_round.round_id)
    if len(readers) != len(reading_round.items):
        raise DmwError(ErrorCode.INVALID_VALUE, "Name the readers of every document, in order.")
    if not all(readers):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Each document keeps at least one reader.",
            details={"reason": DOCUMENT_WITHOUT_READER},
        )
    changed = [
        tuple(names) != item.readers
        for names, item in zip(readers, reading_round.items, strict=True)
    ]
    if reading_round.state is not RoundState.OPEN and any(changed):
        raise DmwError(ErrorCode.INVALID_VALUE, "A closed round's readers stay as they were.")
    try:
        return ReadingRound.model_validate(
            {
                **reading_round.model_dump(),
                "leads": tuple(leads),
                "items": [
                    {**item.model_dump(), "readers": tuple(names)}
                    for names, item in zip(readers, reading_round.items, strict=True)
                ],
            }
        )
    except ValidationError as refused:
        raise invalid_round(refused) from refused


def invalid_round(refused: ValidationError) -> DmwError:
    problems = "; ".join(str(problem["msg"]) for problem in refused.errors())
    return DmwError(ErrorCode.INVALID_VALUE, f"The round is not valid: {problems}")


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
