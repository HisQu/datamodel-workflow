"""The bodies of the reading-round routes (`reading_rounds.py`): what a request sends and
what a response serves, built from module D's values.

No `from __future__ import annotations`: FastAPI reads these annotations at runtime.
"""

from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from dmw.data import (
    DocumentReading,
    ItemReruns,
    ItemView,
    MissingItem,
    ReadingUnit,
    RoundState,
    RoundView,
    StatementVerdict,
    Verdict,
    Visibility,
)


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RoundDocumentBody(_Body):
    sources: list[str] = Field(min_length=1, max_length=100, description="Result keys.")
    document: str | None = Field(
        default=None, description="The document read; a single result's own if left out."
    )
    assembled: bool = Field(default=False, description="Read `sources` as one assembled vita.")
    readers: list[str] | None = Field(
        default=None,
        max_length=100,
        description="Who reads it, by account ID; if left out, the `annotators` named on "
        "opening, or everyone who reads in the round a document is added to.",
    )


class OpenRoundBody(_Body):
    title: str = Field(min_length=1, max_length=200)
    annotators: list[str] = Field(
        default=[],
        max_length=100,
        description="Account IDs: the readers of every document that names none; none yet is "
        "fine, readers are added at any time.",
    )
    documents: list[RoundDocumentBody] = Field(min_length=1, max_length=500)
    error_types: str = Field(description="A label list version: a refusal names one of its labels.")
    comment_required_for: list[str] = Field(
        default=[], description="Error types that need a comment."
    )
    slot_types: str = Field(
        description="A label list version: a missing item names one of its labels."
    )
    blind: bool = Field(default=True, description="Annotators see only their own until it closes.")


class AddDocumentsBody(_Body):
    documents: list[RoundDocumentBody] = Field(min_length=1, max_length=500)


class LabelChoiceBody(_Body):
    label_list: str
    keys: list[str]


class DocumentProgressBody(_Body):
    erased: bool
    """Whether a result it reads was erased; its verdicts are kept."""
    units: dict[ReadingUnit, int]
    """Its units of each kind now (none once a result it reads was erased)."""
    judged: dict[str, dict[ReadingUnit, int]]
    """The units of each kind judged, by account ID: every annotator's for a lead, else the
    caller's own alone."""


class RoundItemBody(_Body):
    number: int
    """Its place in the round, which every link and record names it by; it never moves."""
    document: str
    sources: list[str]
    assembled: bool
    readers: list[str]
    """Who reads it, as `annotators`."""
    part: str
    """What it reads: the segment a regest's Run was about, else the document itself."""
    progress: DocumentProgressBody | None
    """`null` for who manages the round and does not open this document."""


class RoundBody(_Body):
    """A round as the caller is told of it (module D's `RoundView`)."""

    round_id: str
    project_id: str
    title: str
    leads: list[str]
    """Who leads it, for a lead and who manages the round; a reader is not told, so finds none."""
    annotators: list[str]
    """Who reads a document of it, in the order first named, for a lead and who manages the
    round; a reader finds themselves alone."""
    documents: list[RoundItemBody]
    """In the round's order: a reader's own; every one for a lead and who manages the round."""
    error_types: LabelChoiceBody
    comment_required_for: list[str]
    slot_types: LabelChoiceBody
    blind: bool
    state: RoundState
    opened_at: datetime
    closed_at: datetime | None
    sees: Visibility
    """Whose verdicts the caller reads: `all`, `own` while a blind round is open, or `none` for
    who manages the round by the right to run reading rounds without leading or reading it."""
    may_delete: bool
    """The caller holds the right to run reading rounds and nobody judged or commented yet."""
    holds_right: bool
    """The caller holds the project's right to run reading rounds: they change who leads and
    reads; only a named lead reads every verdict, closes and exports."""

    @classmethod
    def of(cls, view: RoundView) -> Self:
        return cls(
            round_id=view.round_id,
            project_id=view.project_id,
            title=view.title,
            leads=list(view.leads),
            annotators=list(view.annotators),
            documents=[
                RoundItemBody(
                    number=number,
                    **item.model_dump(),
                    part=view.parts[number],
                    progress=DocumentProgressBody(
                        erased=number in view.erased,
                        units=view.units.get(number, {}),
                        judged=view.judged.get(number, {}),
                    )
                    if number in view.opened
                    else None,
                )
                for number, item in view.documents.items()
            ],
            error_types=LabelChoiceBody(**view.error_types.model_dump()),
            comment_required_for=list(view.comment_required_for),
            slot_types=LabelChoiceBody(**view.slot_types.model_dump()),
            blind=view.blind,
            state=view.state,
            opened_at=view.opened_at,
            closed_at=view.closed_at,
            sees=view.visibility,
            may_delete=view.may_delete,
            holds_right=view.by_right,
        )


class RoundListBody(_Body):
    items: list[RoundBody]
    may_open: bool = Field(
        description="Whether the caller may open a round here: they curate the project's "
        "knowledge data, as opening one asks."
    )
    statement_class: str = Field(
        description="The project's statement class: an error type attached to it applies to "
        "the marked words every statement has."
    )


class RoundPeopleBody(_Body):
    leads: list[str] = Field(
        max_length=20, description="Account IDs; a lead may also read, and none is fine."
    )
    readers: list[list[str]] = Field(
        min_length=1,
        max_length=500,
        description="By document, in order: who reads it, by account ID. A reader taken off "
        "keeps their verdicts in the round's record.",
    )


class PutVerdictBody(_Body):
    number: int = Field(ge=1, description="The statement's number in the document.")
    verdict: Verdict
    error_type: str | None = None
    comment: str = Field(default="", max_length=4000)
    part: str | None = Field(
        default=None,
        description="The part of the statement an error is reported on (its IRI), one of "
        "`parts`; a refusal reports it, an acceptance withdraws it. None: the statement.",
    )


class VerdictBody(PutVerdictBody):
    annotator: str
    at: datetime

    @classmethod
    def of(cls, verdict: StatementVerdict) -> Self:
        return cls(**verdict.model_dump(exclude={"round_id", "item", "statement_digest"}))


class TextPlaceBody(_Body):
    start: int = Field(ge=0, description="Code points of the document's whole text.")
    end: int = Field(ge=1)


class MissingItemBody(_Body):
    description: str = Field(default="", max_length=2000, description="What the reader says.")
    quote: str = Field(default="", max_length=2000, description="The words it is about.")
    place: TextPlaceBody | None = Field(
        default=None, description="Where the words lie; none for a general comment."
    )
    slot_type: str

    @model_validator(mode="after")
    def _said(self) -> Self:
        MissingItem(**self.model_dump())  # the domain's rule: words, a description, or both
        return self


class PutReadingBody(_Body):
    missing: list[MissingItemBody] = Field(max_length=200)
    seconds_added: int = Field(ge=0, le=3600, description="Time shown since the last save.")


class ReadingBody(_Body):
    annotator: str
    missing: list[MissingItemBody]
    at: datetime

    @classmethod
    def of(cls, reading: DocumentReading) -> Self:
        return cls(**reading.model_dump(exclude={"round_id", "item", "seconds"}))


class SentBody(_Body):
    """A reader's missing items sent to the lead, waiting until a rerun takes them."""

    annotator: str
    staged_at: datetime


class ReturnedRerunBody(_Body):
    """The lead's rerun of a reader's sent items, and what it brought back."""

    reader: str
    staged_at: datetime
    run: str
    """The lead's fork; the reader reads its result here, not the Run."""
    result: str | None
    """The result the agent recorded there: read in the regest view as the item's own."""
    working: bool
    """No result yet, and the agent is at work."""


class RoundDocumentReadingBody(_Body):
    verdicts: list[VerdictBody]
    readings: list[ReadingBody]
    reader_numbers: dict[str, int]
    """By account ID, the place among the round's readers of who is named here and still reads
    in it: "Reader 3" is the same person to everyone."""
    applying: dict[int, list[str]]
    """By statement number: the error types that apply to it, the only ones a refusal of it
    may name, in the list's order."""
    sent: list[SentBody]
    """Sent items: a reader's own, the lead every reader's."""
    reruns: list[ReturnedRerunBody]
    """The lead's reruns of them, in order: a reader's own, the lead every reader's."""
    parts: dict[int, dict[str, list[str]]]
    """By statement number: the mentions an entity's own statement holds, each judged on its
    own, by IRI, with the error types that apply to it."""
    units: dict[int, ReadingUnit]
    """By statement number: what a reader judges it as, by the project's view; a statement
    without one is not judged on its own."""
    instructions: list[str]
    """The exact version of each instruction file its results' extractions were given and the
    caller may read: skills, their Markdown files, those a prompt was filled from (PRV-183)."""

    @classmethod
    def of(
        cls, view: ItemView, reruns: ItemReruns, working: set[str], instructions: list[str]
    ) -> Self:
        return cls(
            verdicts=[VerdictBody.of(verdict) for verdict in view.verdicts],
            readings=[ReadingBody.of(reading) for reading in view.readings],
            reader_numbers=view.reader_numbers,
            applying={number: list(keys) for number, keys in view.applying.items()},
            sent=[SentBody(annotator=s.annotator, staged_at=s.staged_at) for s in reruns.staged],
            reruns=[
                ReturnedRerunBody(
                    reader=r.rerun.reader,
                    staged_at=r.rerun.staged_at,
                    run=r.rerun.run,
                    result=None if r.result is None else str(r.result),
                    working=r.rerun.run in working,
                )
                for r in reruns.reruns
            ],
            parts={
                number: {part: list(keys) for part, keys in offered.items()}
                for number, offered in view.parts.items()
            },
            units=view.units,
            instructions=instructions,
        )
