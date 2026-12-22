"""Reading rounds (`domain/reading_rounds.py`): opened by a lead over exact results, judged
statement by statement by its annotators, blind until the lead closes it, then exported.
The statements and their digests are module D's, read from the recorded results; the web app
never sends a digest. Who may open a round is module A's check, at the route."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from pydantic import ValidationError

from dmw.content.public.project import ancestors
from dmw.data.knowledge.domain.reading_round_changes import (
    check_right,
    closed,
    deleted,
    with_documents,
    with_people,
)
from dmw.data.knowledge.domain.reading_round_export import (
    RoundExport,
    round_export,
)
from dmw.data.knowledge.domain.reading_rounds import (
    DocumentReading,
    ReadingRound,
    ReadingRoundId,
    RoundState,
    StatementVerdict,
    Verdict,
    Visibility,
    check_lead,
    check_missing,
    check_verdict,
    check_writable,
    current_verdicts,
    invalid_round,
    leads_it,
    opens,
    readable_item,
    reads_no_longer,
    round_not_found,
    seen_by,
    told_everyone,
    told_items,
)
from dmw.data.knowledge.domain.reading_units import (
    Offers,
    judged_units,
    offers,
    statement_triples,
    unit_counts,
)
from dmw.data.knowledge.services.reading_round_documents import (
    RoundDocuments,
    erased_items,
    part_read,
)
from dmw.data.knowledge.services.reading_round_values import (
    ItemView,
    RoundView,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.data.knowledge.domain.facts import ExtractionFacts
    from dmw.data.knowledge.domain.reading_round_changes import RoundRule
    from dmw.data.knowledge.domain.reading_rounds import MissingItem, RoundItem
    from dmw.data.knowledge.services.accepted_data import AcceptedData
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.data.knowledge.services.reading_round_values import (
        ItemRequest,
        RoundOpening,
        UnitClasses,
    )
    from dmw.kernel.refs import ResultKey


@final
class ReadingRounds:
    __slots__ = ("_context", "_documents")

    def __init__(self, context: KnowledgeContext, accepted_data: AcceptedData) -> None:
        self._context = context
        self._documents = RoundDocuments(context, accepted_data)

    async def open(self, project_id: str, lead: str, opening: RoundOpening) -> ReadingRound:
        """A new open round; one that breaks a round's rules is `invalid_value`, with why."""
        sources = await self._documents.sources(opening.items)
        items = self._documents.admitted(project_id, opening.items, sources, opening.annotators)
        try:
            reading_round = ReadingRound(
                round_id=str(ReadingRoundId.generate()),
                project_id=project_id,
                title=opening.title,
                leads=(lead,),
                items=items,
                error_types=opening.error_types,
                comment_required_for=opening.comment_required_for,
                slot_types=opening.slot_types,
                blind=opening.blind,
                state=RoundState.OPEN,
                opened_at=self._context.now(),
            )
        except ValidationError as refused:
            raise invalid_round(refused) from refused
        await self._context.records.reading_rounds.insert(reading_round)
        return reading_round

    async def of_person(
        self, project_id: str, person: str, *, by_right: bool = False
    ) -> list[ReadingRound]:
        """The rounds `person` leads or reads in; every round of the project `by_right`."""
        records = self._context.records.reading_rounds
        return await records.of_person(project_id, None if by_right else person)

    async def project_of(self, round_id: str) -> str:
        """The project a round belongs to, for module A's checks; a deleted one is not found."""
        reading_round = await self._round(round_id)
        if reading_round.state is RoundState.DELETED:
            raise round_not_found(round_id)
        return reading_round.project_id

    async def view(
        self,
        round_id: str,
        person: str,
        classes: UnitClasses | None = None,
        *,
        by_right: bool = False,
    ) -> RoundView:
        """The round as `person` is told of it; `by_right` (module A's answer), known to who
        manages it, and deletable while nobody judged."""
        reading_round, seen = await self._seen(round_id, person, by_right=by_right)
        lead = leads_it(reading_round, person)
        everyone = told_everyone(reading_round, person, by_right=by_right)
        documents = told_items(reading_round, person, by_right=by_right)
        opened = {n: item for n, item in documents.items() if opens(reading_round, person, item)}
        # How far the others got is a lead's to follow; verdicts are read on their document.
        verdicts = (
            await self._context.records.reading_verdicts.list_for(
                round_id, None if lead else person
            )
            if opened
            else []
        )
        sources = await self._documents.sources(list(documents.values()))
        erased = erased_items(opened, sources)
        read = {number: item for number, item in opened.items() if number not in erased}
        digests = {
            number: self._documents.digests(reading_round.project_id, item, sources)
            for number, item in read.items()
        }
        found = {
            number: await self._offers(reading_round, item, sources, classes)
            for number, item in read.items()
            if classes is not None
        }
        current = current_verdicts(verdicts, digests, erased)
        return RoundView(
            round_id=reading_round.round_id,
            project_id=reading_round.project_id,
            title=reading_round.title,
            error_types=reading_round.error_types,
            comment_required_for=reading_round.comment_required_for,
            slot_types=reading_round.slot_types,
            blind=reading_round.blind,
            state=reading_round.state,
            opened_at=reading_round.opened_at,
            closed_at=reading_round.closed_at,
            leads=reading_round.leads if everyone else (),
            annotators=reading_round.annotators if everyone else (person,),
            documents=documents,
            visibility=seen,
            opened=frozenset(opened),
            judged=judged_units(current, {number: each.units for number, each in found.items()}),
            units={number: unit_counts(each) for number, each in found.items()},
            parts={number: part_read(item, sources) for number, item in documents.items()},
            erased=erased,
            may_delete=by_right and not await self._judged(round_id),
            by_right=by_right,
        )

    async def item(
        self, round_id: str, person: str, item: int, classes: UnitClasses, *, by_right: bool = False
    ) -> ItemView:
        reading_round, seen = await self._seen(round_id, person, by_right=by_right)
        selected = readable_item(reading_round, person, item)
        sources = await self._documents.sources([selected])
        digests = self._documents.digests(reading_round.project_id, selected, sources)
        only = None if seen is Visibility.ALL else person
        records = self._context.records
        verdicts = [
            v for v in await records.reading_verdicts.list_for(round_id, only) if v.item == item
        ]
        # Another's reading without a comment says only that they opened it: nothing they gave.
        readings = [
            r
            for r in await records.readings.list_for(round_id, only)
            if r.item == item and (r.missing or r.annotator == person)
        ]
        offered = await self._offers(reading_round, selected, sources, classes)
        lead = leads_it(reading_round, person)
        current = current_verdicts(verdicts, {item: digests})
        named = {v.annotator for v in current} | {r.annotator for r in readings}
        return ItemView(
            reading_round=reading_round,
            item=item,
            verdicts=tuple(current),
            readings=tuple(readings),
            reader_numbers={
                reader: number
                for number, reader in enumerate(reading_round.annotators, start=1)
                if lead or reader in named
            },
            applying=offered.whole,
            parts=offered.parts,
            units=offered.units,
        )

    async def check_still_reads(
        self, round_id: str, person: str, item: int, *, writing: bool = False
    ) -> None:
        """Refuse, with why, someone taken off a document they gave something on, before it is
        "not found" to them; a lead still opens it, but writes on it no more. Nobody else is
        told anything here."""
        reading_round = await self._round(round_id)
        numbered = dict(enumerate(reading_round.items, start=1))
        if item not in numbered or person in numbered[item].readers:
            return
        if leads_it(reading_round, person) and not writing:
            return
        records = self._context.records
        given = {each.item for each in await records.reading_verdicts.list_for(round_id, person)}
        given |= {each.item for each in await records.readings.list_for(round_id, person)}
        if item in given:
            raise reads_no_longer()

    async def judge(  # noqa: PLR0913 - the annotator, the statement and the verdict's parts
        self,
        round_id: str,
        annotator: str,
        item: int,
        number: int,
        verdict: Verdict,
        *,
        error_type: str | None,
        comment: str,
        classes: UnitClasses,
        part: str | None = None,
    ) -> StatementVerdict:
        reading_round = await self._round(round_id)
        selected = check_writable(reading_round, annotator, item)
        sources = await self._documents.sources([selected])
        digests = self._documents.digests(reading_round.project_id, selected, sources)
        if number not in digests:
            raise DmwError(ErrorCode.INVALID_VALUE, "The document has no such statement.")
        applying: tuple[str, ...] = ()
        if verdict is Verdict.REFUSE or part is not None:
            offered = await self._offers(reading_round, selected, sources, classes)
            if part is not None and part not in offered.parts[number]:
                raise DmwError(ErrorCode.INVALID_VALUE, "No error is reported on this part.")
            applying = offered.whole[number] if part is None else offered.parts[number][part]
        judged = StatementVerdict(
            round_id=round_id,
            annotator=annotator,
            item=item,
            number=number,
            statement_digest=digests[number],
            verdict=verdict,
            error_type=error_type,
            comment=comment,
            at=self._context.now(),
            part=part,
        )
        check_verdict(reading_round, judged, applying)
        await self._context.records.reading_verdicts.store(judged)
        return judged

    async def save_reading(
        self,
        round_id: str,
        annotator: str,
        item: int,
        *,
        missing: Sequence[MissingItem],
        seconds_added: int,
    ) -> DocumentReading:
        """The annotator's missing items as they are now, and the time they read it longer."""
        reading_round = await self._round(round_id)
        check_writable(reading_round, annotator, item)
        check_missing(reading_round, missing)
        readings = self._context.records.readings
        earlier = [r for r in await readings.list_for(round_id, annotator) if r.item == item]
        reading = DocumentReading(
            round_id=round_id,
            annotator=annotator,
            item=item,
            missing=tuple(missing),
            seconds=(earlier[0].seconds if earlier else 0) + seconds_added,
            at=self._context.now(),
        )
        await readings.store(reading)
        return reading

    async def close(self, round_id: str, person: str, *, by_right: bool = False) -> ReadingRound:
        at = self._context.now()
        return await self._change(
            round_id, person, lambda now: closed(now, person, at), by_right=by_right
        )

    async def change_people(
        self,
        round_id: str,
        person: str,
        leads: Sequence[str],
        readers: Sequence[Sequence[str]],
        *,
        by_right: bool = False,
    ) -> ReadingRound:
        """Who holds the right sets the leads and each document's readers. A reader taken off keeps
        their verdicts and comments in the round's record; they no longer read it there."""

        def named(now: ReadingRound) -> ReadingRound:
            return with_people(now, leads, readers, by_right=by_right)

        return await self._change(round_id, person, named, by_right=by_right)

    async def add_documents(
        self,
        round_id: str,
        person: str,
        requests: Sequence[ItemRequest],
        *,
        by_right: bool = False,
    ) -> ReadingRound:
        """Who holds the right adds documents to the open round, checked as at opening; one that
        names no readers is read by everyone who reads in the round now."""
        sources = await self._documents.sources(requests)

        def added(now: ReadingRound) -> ReadingRound:
            check_right(by_right=by_right)
            items = self._documents.admitted(now.project_id, requests, sources, now.annotators)
            return with_documents(now, items, by_right=by_right)

        return await self._change(round_id, person, added, by_right=by_right)

    async def delete(self, round_id: str, person: str, *, by_right: bool = False) -> None:
        """Who holds the right deletes a round with no verdict and no comment; the record of who did
        and when stays, and the round is gone for everyone."""
        judged, at = await self._judged(round_id), self._context.now()

        def gone(now: ReadingRound) -> ReadingRound:
            return deleted(now, person, at, judged=judged, by_right=by_right)

        await self._change(round_id, person, gone, by_right=by_right)

    async def _change(
        self,
        round_id: str,
        person: str,
        rule: RoundRule,
        *,
        by_right: bool,
    ) -> ReadingRound:
        """`rule` applied to the round, if it is known to `person`; else it is not found."""

        def known(now: ReadingRound) -> ReadingRound:
            seen_by(now, person, by_right=by_right)
            return rule(now)

        return await self._context.records.reading_rounds.change(round_id, known)

    async def _judged(self, round_id: str) -> bool:
        """Whether the round holds anyone's verdict or comment: then it is closed, never deleted."""
        if await self._context.records.reading_verdicts.list_for(round_id, None):
            return True
        readings = await self._context.records.readings.list_for(round_id, None)
        return any(reading.missing for reading in readings)

    async def export(
        self, round_id: str, person: str, classes: UnitClasses, *, by_right: bool = False
    ) -> RoundExport:
        reading_round, _ = await self._seen(round_id, person, by_right=by_right)
        check_lead(reading_round, person)
        sources = await self._documents.sources(reading_round.items)
        erased = erased_items(dict(enumerate(reading_round.items, start=1)), sources)
        statements = {
            index: self._documents.statements(
                reading_round.project_id,
                item,
                sources,
                (await self._offers(reading_round, item, sources, classes)).units,
            )
            for index, item in enumerate(reading_round.items, start=1)
            if index not in erased
        }
        records = self._context.records
        return round_export(
            reading_round,
            statements,
            erased,
            await records.reading_verdicts.list_for(round_id, None),
            await records.readings.list_for(round_id, None),
            await records.staged_readings.list_for(round_id, None),
        )

    async def _round(self, round_id: str) -> ReadingRound:
        reading_round = await self._context.records.reading_rounds.find(round_id)
        if reading_round is None:
            raise round_not_found(round_id)
        return reading_round

    async def _seen(
        self, round_id: str, person: str, *, by_right: bool = False
    ) -> tuple[ReadingRound, Visibility]:
        reading_round = await self._round(round_id)
        return reading_round, seen_by(reading_round, person, by_right=by_right)

    async def _offers(
        self,
        reading_round: ReadingRound,
        item: RoundItem,
        sources: Mapping[ResultKey, ExtractionFacts],
        classes: UnitClasses,
    ) -> Offers:
        instance, numbered = self._documents.numbered(reading_round.project_id, item, sources)
        terms = await classes.label_terms(reading_round.error_types.label_list)
        parents = await classes.class_parents(instance.model) if any(terms.values()) else {}
        return offers(
            {number: statement_triples(statement) for number, statement in numbered.items()},
            terms,
            lambda kind: ancestors(kind, parents),
            await classes.unit_shapes(instance.model),
            self._context.mapping_for(reading_round.project_id).terms.assertion_class,
        )
