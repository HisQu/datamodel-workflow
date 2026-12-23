"""Reading rounds (validation studies): a curator of the project's knowledge data opens one
over exact results and names its annotators and two label lists; annotators (Readers will
do) judge each statement, blind to the others while the round is open; the curators change
who reads which document and who leads, add documents while it is open, and delete it while
nobody judged; a named lead reads
every verdict, closes the round and exports the verdicts for the agreement statistics, which
are computed outside DMW.
Module D keeps the round's own rules (who sees whose verdicts); these routes add module A's.

No `from __future__ import annotations`: FastAPI reads these annotations at runtime.
"""

import csv
import io
from collections.abc import Mapping
from dataclasses import asdict, dataclass, fields
from typing import Literal

from fastapi import APIRouter, Response, status

from dmw.accounts import Action, ItemResource, ProjectResource
from dmw.api.composition.result_curation import knowledge_data_curation
from dmw.api.composition.result_instructions import ResultInstructions
from dmw.api.content_reads import ContentReads
from dmw.api.routes.data.dependencies import (
    DATA_READ_RESPONSES,
    DATA_WRITE_RESPONSES,
    Caller,
    ContentReader,
    DataCaller,
)
from dmw.api.routes.data.reading_round_bodies import (
    AddDocumentsBody,
    OpenRoundBody,
    PutReadingBody,
    PutVerdictBody,
    ReadingBody,
    RoundBody,
    RoundDocumentBody,
    RoundDocumentReadingBody,
    RoundListBody,
    RoundPeopleBody,
    VerdictBody,
)
from dmw.content.public.project import ClassParents, class_parents
from dmw.data import (
    ItemRequest,
    LabelChoice,
    MissingItem,
    MissingItemRow,
    RoundOpening,
    RoundView,
    StatementRow,
    UnitShapes,
    round_not_found,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId
from dmw.kernel.refs import CollectionVersionRef, VersionRef

reading_rounds_router = APIRouter(tags=["knowledge data"])


def _opening(project: ProjectId) -> tuple[Action, ItemResource]:
    """The right to run reading rounds: curating the project's knowledge data. It opens rounds
    and manages every round of the project: who leads and reads, and deleting (the owner,
    19 Dec: "its up to the ones who make those reading rounds and have rights to do reading
    riound to assign users"). A round's verdicts are read by its named leads."""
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
    named = {*body.annotators, *_named(body.documents)}
    # Opening can name no reader yet: they are added once they have an account.
    await _check_may(caller, project, named, (Action.COMMENT, ProjectResource(project)))
    opening = RoundOpening(
        title=body.title,
        annotators=tuple(body.annotators),
        items=_requests(body.documents),
        error_types=await _labels(body.error_types, caller, content),
        comment_required_for=tuple(body.comment_required_for),
        slot_types=await _labels(body.slot_types, caller, content),
        blind=body.blind,
    )
    lead = str(caller.principal.user_id)
    opened = await caller.knowledge.reading_rounds.open(project_id, lead, opening)
    classes = _ContentClasses(project_id, caller, content)
    view = await caller.knowledge.reading_rounds.view(opened.round_id, lead, classes, by_right=True)
    return RoundBody.of(view)


@reading_rounds_router.get(
    "/projects/{project_id}/knowledge-data/reading-rounds",
    summary="The project's reading rounds the caller leads or reads in, newest first; every "
    "round of the project for who holds the right to run them",
    responses=DATA_READ_RESPONSES,
)
async def list_rounds(project_id: str, caller: Caller, content: ContentReader) -> RoundListBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    person = str(caller.principal.user_id)
    rounds = caller.knowledge.reading_rounds
    classes = _ContentClasses(project_id, caller, content)
    may_open = await caller.accounts.access.can(caller.principal, *_opening(project))
    views = [
        await rounds.view(r.round_id, person, classes, by_right=may_open)
        for r in await rounds.of_person(project_id, person, by_right=may_open)
    ]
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
    view = await round_view(round_id, caller, Action.READ_PROJECT, item=item)
    person = str(caller.principal.user_id)
    classes = _ContentClasses(view.project_id, caller, content)
    by_right = view.by_right
    reruns = await caller.knowledge.round_reruns.of_item(round_id, person, item, by_right=by_right)
    # The round serves its reruns' state itself: a reader may not read the lead's Run.
    working = {
        r.rerun.run
        for r in reruns.reruns
        if r.result is None
        and (await caller.threads.reads.record(ThreadId.parse(r.rerun.run))).open_turn_id
    }
    reading = await caller.knowledge.reading_rounds.item(
        round_id, person, item, classes, by_right=by_right
    )
    instructions = ResultInstructions(caller.knowledge, caller.threads, content)
    given = await instructions.given_to(reading.reading_round.items[item - 1].sources)
    return RoundDocumentReadingBody.of(reading, reruns, working, given)


@reading_rounds_router.put(
    "/knowledge-data/reading-rounds/{round_id}/documents/{item}/verdicts",
    summary="The caller's verdict on one statement; it replaces their earlier one",
    responses=DATA_WRITE_RESPONSES,
)
async def put_verdict(
    round_id: str, item: int, body: PutVerdictBody, caller: Caller, content: ContentReader
) -> VerdictBody:
    view = await round_view(round_id, caller, Action.COMMENT, item=item)
    verdict = await caller.knowledge.reading_rounds.judge(
        round_id,
        str(caller.principal.user_id),
        item,
        body.number,
        body.verdict,
        error_type=body.error_type,
        comment=body.comment,
        classes=_ContentClasses(view.project_id, caller, content),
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
    await round_view(round_id, caller, Action.COMMENT, item=item)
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
    view = await round_view(round_id, caller, Action.READ_PROJECT)
    await caller.knowledge.reading_rounds.close(
        round_id, str(caller.principal.user_id), by_right=view.by_right
    )
    return RoundBody.of(await round_view(round_id, caller, Action.READ_PROJECT, content))


@reading_rounds_router.put(
    "/knowledge-data/reading-rounds/{round_id}/people",
    summary="Set the round's leads and who reads each document, at any time (who holds the right "
    "to run reading rounds); a person may be both. Nothing is returned: who hands the round "
    "over may no longer read it",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=DATA_WRITE_RESPONSES,
)
async def put_round_people(round_id: str, body: RoundPeopleBody, caller: Caller) -> None:
    view = await _managed_round(round_id, caller)
    project = ProjectId.parse(view.project_id)
    # Only who is added is checked: a lead or reader already there stays without it. Any member
    # who may take part may lead (19 Dec: "no restrictions"); people and delete stay the right's.
    added = {r for readers in body.readers for r in readers} - set(view.annotators)
    added |= set(body.leads) - set(view.leads)
    await _check_may(caller, project, added, (Action.COMMENT, ProjectResource(project)))
    await caller.knowledge.reading_rounds.change_people(
        round_id, str(caller.principal.user_id), body.leads, body.readers, by_right=True
    )


@reading_rounds_router.post(
    "/knowledge-data/reading-rounds/{round_id}/documents",
    summary="Add documents to an open round, after the ones it has (who holds the right to run "
    "reading rounds); without `readers`, everyone who reads in the round now reads them. The "
    "same results a second time are refused",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=DATA_WRITE_RESPONSES,
)
async def add_round_documents(round_id: str, body: AddDocumentsBody, caller: Caller) -> None:
    view = await _managed_round(round_id, caller)
    named = _named(body.documents) - set(view.annotators)
    project = ProjectId.parse(view.project_id)
    await _check_may(caller, project, named, (Action.COMMENT, ProjectResource(project)))
    await caller.knowledge.reading_rounds.add_documents(
        round_id, str(caller.principal.user_id), _requests(body.documents), by_right=True
    )


@reading_rounds_router.delete(
    "/knowledge-data/reading-rounds/{round_id}",
    summary="Delete a round that holds no verdict and no comment (who holds the right to run "
    "reading rounds); one that does is closed instead",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=DATA_WRITE_RESPONSES,
)
async def delete_round(round_id: str, caller: Caller) -> None:
    await _managed_round(round_id, caller)
    await caller.knowledge.reading_rounds.delete(
        round_id, str(caller.principal.user_id), by_right=True
    )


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
        _ContentClasses(view.project_id, caller, content),
        by_right=view.by_right,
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
    round_id: str,
    caller: DataCaller,
    action: Action,
    content: ContentReads | None = None,
    *,
    item: int | None = None,
) -> RoundView:
    """The round as the caller sees it, if they are in it or manage it by the right to run
    reading rounds, and may still take `action` in its project; else it is not found. With
    `content`, its progress by unit, read from the project. With `item`, someone who gave
    something on that document and reads it no more is told so."""
    rounds, person = caller.knowledge.reading_rounds, str(caller.principal.user_id)
    project_id = await rounds.project_of(round_id)
    project = ProjectId.parse(project_id)
    if not await caller.may(Action.READ_PROJECT, project):
        raise round_not_found(round_id)
    if item is not None:
        writing = action is Action.COMMENT
        await rounds.check_still_reads(round_id, person, item, writing=writing)
    by_right = await caller.accounts.access.can(caller.principal, *_opening(project))
    classes = None if content is None else _ContentClasses(project_id, caller, content)
    view = await rounds.view(round_id, person, classes, by_right=by_right)
    await caller.require(action, project)
    return view


async def _managed_round(round_id: str, caller: DataCaller) -> RoundView:
    """The round whole, as who manages it is told of it; refused to anyone else who knows it."""
    view = await round_view(round_id, caller, Action.READ_PROJECT)
    project = ProjectId.parse(view.project_id)
    await caller.accounts.access.require(caller.principal, *_opening(project))
    if view.by_right:
        return view
    # Given the right since the round was read: what they were told of it before is not all of it.
    person = str(caller.principal.user_id)
    return await caller.knowledge.reading_rounds.view(round_id, person, by_right=True)


def _requests(documents: list[RoundDocumentBody]) -> tuple[ItemRequest, ...]:
    return tuple(
        ItemRequest(tuple(item.sources), item.document, item.assembled, tuple(item.readers or ()))
        for item in documents
    )


def _named(documents: list[RoundDocumentBody]) -> set[str]:
    return {reader for item in documents for reader in item.readers or ()}


async def _check_may(
    caller: DataCaller,
    project: ProjectId,
    people: set[str],
    asked: tuple[Action, ProjectResource | ItemResource],
) -> None:
    """Refuse the first named account that may not take `asked` in the project, by ID."""
    if not people:
        return
    allowed = {
        str(person.id)
        for person in await caller.accounts.access_lists.people_who_may(
            caller.principal, project, *asked
        )
    }
    for person in sorted(people - allowed):
        message = f"Account {person} may not take this part in this project ({asked[0]})."
        details = {"annotator": person, "reason": "round_person_not_allowed"}
        raise DmwError(ErrorCode.INVALID_VALUE, message, details=details)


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
        _, view = await self.content.bound_view(CollectionVersionRef.parse(model), statement_class)
        mentions = view.mentions or view.evidence.classes
        claims = () if view.statements is None else view.statements.content
        entities = (iri for group in view.entities for iri in group.classes)
        evidence = frozenset(view.evidence.classes)
        kinds = frozenset(view.kind_properties or ())
        return UnitShapes(
            frozenset(claims), frozenset(entities), frozenset(mentions), evidence, kinds
        )
