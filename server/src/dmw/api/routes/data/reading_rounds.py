"""Reading rounds (validation studies): a curator of the project's knowledge data opens one
over exact results and names its annotators and two label lists; annotators (Readers will
do) judge each statement, blind to the others while the round is open; the lead closes it
and exports the verdicts for the agreement statistics, which are computed outside DMW.
Module D keeps the round's own rules (who sees whose verdicts); these routes add module A's.
Built provisionally, awaiting acceptance.

No `from __future__ import annotations`: FastAPI reads these annotations at runtime.
"""

import csv
import io
from collections.abc import Mapping
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from typing import Literal, Self

from fastapi import APIRouter, Response, status
from pydantic import BaseModel, ConfigDict, Field, model_validator

from dmw.accounts import Action, ItemResource, ProjectResource
from dmw.api.content_reads import ContentReads
from dmw.api.routes.data.dependencies import (
    DATA_READ_RESPONSES,
    DATA_WRITE_RESPONSES,
    Caller,
    ContentReader,
    DataCaller,
    knowledge_data_curation,
)
from dmw.content.public.project import ClassParents, class_parents
from dmw.data import (
    DocumentReading,
    ItemRequest,
    ItemReruns,
    ItemView,
    LabelChoice,
    MissingItem,
    MissingItemRow,
    ReadingUnit,
    RoundOpening,
    RoundState,
    RoundView,
    StatementRow,
    StatementVerdict,
    UnitShapes,
    Verdict,
    Visibility,
    round_not_found,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId
from dmw.kernel.refs import CollectionVersionRef, VersionRef

reading_rounds_router = APIRouter(tags=["knowledge data"])


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RoundDocumentBody(_Body):
    sources: list[str] = Field(min_length=1, max_length=100, description="Result keys.")
    document: str | None = Field(
        default=None, description="The document read; a single result's own if left out."
    )
    assembled: bool = Field(default=False, description="Read `sources` as one assembled vita.")


class OpenRoundBody(_Body):
    title: str = Field(min_length=1, max_length=200)
    annotators: list[str] = Field(min_length=1, max_length=100, description="Account IDs.")
    documents: list[RoundDocumentBody] = Field(min_length=1, max_length=500)
    error_types: str = Field(description="A label list version: a refusal names one of its labels.")
    comment_required_for: list[str] = Field(
        default=[], description="Error types that need a comment."
    )
    slot_types: str = Field(
        description="A label list version: a missing item names one of its labels."
    )
    blind: bool = Field(default=True, description="Annotators see only their own until it closes.")


class LabelChoiceBody(_Body):
    label_list: str
    keys: list[str]


class RoundBody(_Body):
    round_id: str
    project_id: str
    title: str
    lead: str
    annotators: list[str]
    documents: list[RoundDocumentBody]
    error_types: LabelChoiceBody
    comment_required_for: list[str]
    slot_types: LabelChoiceBody
    blind: bool
    state: RoundState
    opened_at: datetime
    closed_at: datetime | None
    sees: Visibility
    """Whose verdicts the caller reads: `all`, or `own` while a blind round is open."""
    judged: list[dict[str, dict[ReadingUnit, int]]]
    """By document, in order: the units of each kind each annotator judged, by account ID; while
    a blind round is open, an annotator's own alone."""
    units: list[dict[ReadingUnit, int]]
    """By document, in order: its units of each kind now (none once a result it reads was
    erased)."""
    parts: list[str]
    """By document, in order: what it reads, the segment a regest's Run was about, else the
    document itself."""
    erased: list[bool]
    """By document, in order: whether a result it reads was erased; its verdicts are kept."""

    @classmethod
    def of(cls, view: RoundView) -> Self:
        reading_round, numbers = view.reading_round, range(1, len(view.reading_round.items) + 1)
        return cls(
            **reading_round.model_dump(exclude={"items", "reruns"}),
            documents=[RoundDocumentBody(**item.model_dump()) for item in reading_round.items],
            sees=view.visibility,
            judged=[view.judged.get(index, {}) for index in numbers],
            units=[view.units.get(index, {}) for index in numbers],
            parts=[view.parts[index] for index in numbers],
            erased=[index in view.erased for index in numbers],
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
    seconds: int
    at: datetime

    @classmethod
    def of(cls, reading: DocumentReading) -> Self:
        return cls(**reading.model_dump(exclude={"round_id", "item"}))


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

    @classmethod
    def of(cls, view: ItemView, reruns: ItemReruns, working: set[str]) -> Self:
        return cls(
            verdicts=[VerdictBody.of(verdict) for verdict in view.verdicts],
            readings=[ReadingBody.of(reading) for reading in view.readings],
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
        )


def _opening(project: ProjectId) -> tuple[Action, ItemResource]:
    """What opening a round asks of its lead: curating the project's knowledge data."""
    return Action.REVIEW_CHANGE, knowledge_data_curation(project)


@reading_rounds_router.post(
    "/projects/{project_id}/knowledge-data/reading-rounds",
    summary="Open a reading round over exact results, for named annotators",
    status_code=status.HTTP_201_CREATED,
    responses=DATA_WRITE_RESPONSES,
)
async def open_round(
    project_id: str, body: OpenRoundBody, caller: Caller, content: ContentReader
) -> RoundBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    await caller.accounts.access.require(caller.principal, *_opening(project))
    judges = await caller.accounts.access_lists.people_who_may(
        caller.principal, project, Action.COMMENT, ProjectResource(project)
    )
    allowed = {str(person.id) for person in judges}
    for annotator in body.annotators:
        if annotator not in allowed:
            message = f"Account {annotator} may not judge in this project (it needs comment)."
            raise DmwError(ErrorCode.INVALID_VALUE, message, details={"annotator": annotator})
    opening = RoundOpening(
        title=body.title,
        annotators=tuple(body.annotators),
        items=tuple(
            ItemRequest(tuple(item.sources), item.document, item.assembled)
            for item in body.documents
        ),
        error_types=await _labels(body.error_types, caller, content),
        comment_required_for=tuple(body.comment_required_for),
        slot_types=await _labels(body.slot_types, caller, content),
        blind=body.blind,
    )
    lead = str(caller.principal.user_id)
    opened = await caller.knowledge.reading_rounds.open(project_id, lead, opening)
    classes = _ContentClasses(project_id, caller, content)
    return RoundBody.of(await caller.knowledge.reading_rounds.view(opened.round_id, lead, classes))


@reading_rounds_router.get(
    "/projects/{project_id}/knowledge-data/reading-rounds",
    summary="The project's reading rounds the caller leads or reads in, newest first",
    responses=DATA_READ_RESPONSES,
)
async def list_rounds(project_id: str, caller: Caller, content: ContentReader) -> RoundListBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    person = str(caller.principal.user_id)
    rounds = caller.knowledge.reading_rounds
    classes = _ContentClasses(project_id, caller, content)
    views = [
        await rounds.view(r.round_id, person, classes)
        for r in await rounds.of_person(project_id, person)
    ]
    may_open = await caller.accounts.access.can(caller.principal, *_opening(project))
    return RoundListBody(
        items=[RoundBody.of(view) for view in views],
        may_open=may_open,
        statement_class=caller.knowledge.extractions.statement_class(project_id),
    )


@reading_rounds_router.get(
    "/knowledge-data/reading-rounds/{round_id}",
    summary="A reading round as the caller sees it",
    responses=DATA_READ_RESPONSES,
)
async def read_round(round_id: str, caller: Caller, content: ContentReader) -> RoundBody:
    return RoundBody.of(await round_view(round_id, caller, Action.READ_PROJECT, content))


@reading_rounds_router.get(
    "/knowledge-data/reading-rounds/{round_id}/documents/{item}",
    summary="One document of a round: the verdicts on its statements the caller may see",
    responses=DATA_READ_RESPONSES,
)
async def read_round_document(
    round_id: str, item: int, caller: Caller, content: ContentReader
) -> RoundDocumentReadingBody:
    view = await round_view(round_id, caller, Action.READ_PROJECT)
    person = str(caller.principal.user_id)
    classes = _ContentClasses(view.reading_round.project_id, caller, content)
    reruns = await caller.knowledge.round_reruns.of_item(round_id, person, item)
    # The round serves its reruns' state itself: a reader may not read the lead's Run.
    working = {
        r.rerun.run
        for r in reruns.reruns
        if r.result is None
        and (await caller.threads.reads.record(ThreadId.parse(r.rerun.run))).open_turn_id
    }
    return RoundDocumentReadingBody.of(
        await caller.knowledge.reading_rounds.item(round_id, person, item, classes),
        reruns,
        working,
    )


@reading_rounds_router.put(
    "/knowledge-data/reading-rounds/{round_id}/documents/{item}/verdicts",
    summary="The caller's verdict on one statement; it replaces their earlier one",
    responses=DATA_WRITE_RESPONSES,
)
async def put_verdict(
    round_id: str, item: int, body: PutVerdictBody, caller: Caller, content: ContentReader
) -> VerdictBody:
    view = await round_view(round_id, caller, Action.COMMENT)
    verdict = await caller.knowledge.reading_rounds.judge(
        round_id,
        str(caller.principal.user_id),
        item,
        body.number,
        body.verdict,
        error_type=body.error_type,
        comment=body.comment,
        classes=_ContentClasses(view.reading_round.project_id, caller, content),
        part=body.part,
    )
    return VerdictBody.of(verdict)


@reading_rounds_router.put(
    "/knowledge-data/reading-rounds/{round_id}/documents/{item}/reading",
    summary="The caller's missing items in one document, and the time they read it longer",
    responses=DATA_WRITE_RESPONSES,
)
async def put_reading(
    round_id: str, item: int, body: PutReadingBody, caller: Caller
) -> ReadingBody:
    await round_view(round_id, caller, Action.COMMENT)
    reading = await caller.knowledge.reading_rounds.save_reading(
        round_id,
        str(caller.principal.user_id),
        item,
        missing=[MissingItem(**entry.model_dump()) for entry in body.missing],
        seconds_added=body.seconds_added,
    )
    return ReadingBody.of(reading)


@reading_rounds_router.post(
    "/knowledge-data/reading-rounds/{round_id}/close",
    summary="Close the round (its lead): every annotator then sees every verdict",
    responses=DATA_WRITE_RESPONSES,
)
async def close_round(round_id: str, caller: Caller, content: ContentReader) -> RoundBody:
    await round_view(round_id, caller, Action.READ_PROJECT)
    await caller.knowledge.reading_rounds.close(round_id, str(caller.principal.user_id))
    return RoundBody.of(await round_view(round_id, caller, Action.READ_PROJECT, content))


@reading_rounds_router.get(
    "/knowledge-data/reading-rounds/{round_id}/export",
    summary="One table of the round for the agreement statistics, as CSV (its lead): a row per "
    "unit judged and annotator (unjudged: an empty verdict), or a row per missing item",
    responses=DATA_READ_RESPONSES,
)
async def export_round(
    round_id: str,
    caller: Caller,
    content: ContentReader,
    table: Literal["statements", "missing_items"] = "statements",
) -> Response:
    view = await round_view(round_id, caller, Action.READ_PROJECT)
    rows = await caller.knowledge.reading_rounds.export(
        round_id,
        str(caller.principal.user_id),
        _ContentClasses(view.reading_round.project_id, caller, content),
    )
    kind = StatementRow if table == "statements" else MissingItemRow
    text = io.StringIO()
    writer = csv.DictWriter(text, fieldnames=[field.name for field in fields(kind)])
    writer.writeheader()
    writer.writerows(asdict(row) for row in getattr(rows, table))
    return Response(
        content=text.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="round-{round_id}-{table}.csv"'},
    )


async def round_view(
    round_id: str, caller: DataCaller, action: Action, content: ContentReads | None = None
) -> RoundView:
    """The round as the caller sees it, if they are in it and may still take `action` in its
    project; else it is not found. With `content`, its progress by unit, read from the project."""
    rounds, person = caller.knowledge.reading_rounds, str(caller.principal.user_id)
    view = await rounds.view(round_id, person)
    project = ProjectId.parse(view.reading_round.project_id)
    if not await caller.may(Action.READ_PROJECT, project):
        raise round_not_found(round_id)
    await caller.require(action, project)
    if content is None:
        return view
    return await rounds.view(
        round_id, person, _ContentClasses(view.reading_round.project_id, caller, content)
    )


async def _labels(reference: str, caller: DataCaller, content: ContentReader) -> LabelChoice:
    version = VersionRef.parse(reference)
    await content.require_readable_item(version)
    labels = await caller.content.process_items.open_label_list(version)
    return LabelChoice(label_list=str(version), keys=tuple(label.key for label in labels.labels))


@dataclass(frozen=True, slots=True)
class _ContentClasses:
    """What the round's error types attach to, read from module B through the round's project:
    its label list version's terms, and a data-model version's class parents."""

    project_id: str
    caller: DataCaller
    content: ContentReads

    async def label_terms(self, label_list: str) -> Mapping[str, frozenset[str]]:
        labels = await self.caller.content.process_items.open_label_list(
            VersionRef.parse(label_list)
        )
        return {label.key: frozenset(label.ontology_terms) for label in labels.labels}

    async def class_parents(self, model: str) -> ClassParents:
        project = ProjectId.parse(self.project_id)
        return class_parents((await self.content.result_model(project, model)).triples)

    async def unit_shapes(self, model: str) -> UnitShapes:
        statement_class = self.caller.knowledge.extractions.statement_class(self.project_id)
        _, view = await self.content.bound_view(
            ProjectId.parse(self.project_id), CollectionVersionRef.parse(model), statement_class
        )
        mentions = view.mentions or view.evidence.classes
        claims = () if view.statements is None else view.statements.content
        entities = (iri for group in view.entities for iri in group.classes)
        evidence = frozenset(view.evidence.classes)
        kinds = frozenset(view.kind_properties or ())
        return UnitShapes(
            frozenset(claims), frozenset(entities), frozenset(mentions), evidence, kinds
        )
