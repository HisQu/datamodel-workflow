"""Reading rounds (`domain/reading_rounds.py`): opened by a lead over exact results, judged
statement by statement by its annotators, blind until the lead closes it, then exported.
The statements and their digests are module D's, read from the recorded results; the web app
never sends a digest. Who may open a round is module A's check, at the route."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from pydantic import ValidationError

from dmw.content.public.project import ancestors
from dmw.data.knowledge.domain.facts import AgentGeneration
from dmw.data.knowledge.domain.reading_round_export import (
    RoundExport,
    RoundStatement,
    round_export,
    round_statement,
)
from dmw.data.knowledge.domain.reading_rounds import (
    DocumentReading,
    ReadingRound,
    ReadingRoundId,
    RoundItem,
    RoundState,
    StatementVerdict,
    Verdict,
    Visibility,
    check_lead,
    check_missing,
    check_verdict,
    check_writable,
    closed,
    current_verdicts,
    deleted,
    invalid_round,
    leads_it,
    readable_item,
    round_not_found,
    statement_digest,
    visibility,
    with_people,
)
from dmw.data.knowledge.domain.reading_units import (
    Offers,
    ReadingUnit,
    judged_units,
    offers,
    statement_triples,
    unit_counts,
)
from dmw.data.knowledge.services.reading_round_values import (
    ItemRequest,
    ItemView,
    RoundView,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import SEGMENT_SEPARATOR, ResultKey, VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.data.knowledge.domain.facts import (
        ExtractionFacts,
        InstanceDataFacts,
        RecordedStatement,
    )
    from dmw.data.knowledge.domain.reading_rounds import MissingItem
    from dmw.data.knowledge.services.accepted_data import AcceptedData
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.data.knowledge.services.reading_round_values import RoundOpening, UnitClasses


@final
class ReadingRounds:
    __slots__ = ("_accepted_data", "_context")

    def __init__(self, context: KnowledgeContext, accepted_data: AcceptedData) -> None:
        self._context = context
        self._accepted_data = accepted_data

    async def open(self, project_id: str, lead: str, opening: RoundOpening) -> ReadingRound:
        """A new open round; one that breaks a round's rules is `invalid_value`, with why."""
        try:
            sources = await self._sources(opening.items)
            items = tuple(
                self._item(project_id, request, sources, opening.annotators)
                for request in opening.items
            )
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
        for item in items:
            self._digests(project_id, item, sources)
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
        """The round as `person` reads it; `by_right`, as a lead (module A's answer)."""
        reading_round, seen = await self._seen(round_id, person, by_right=by_right)
        verdicts = await self._context.records.reading_verdicts.list_for(
            round_id, None if seen is Visibility.ALL else person
        )
        sources = await self._sources(reading_round.items)
        digests, erased = self._round_digests(reading_round, sources)
        found = {
            index: await self._offers(reading_round, item, sources, classes)
            for index, item in enumerate(reading_round.items, start=1)
            if classes is not None and index not in erased
        }
        current = current_verdicts(verdicts, digests, erased)
        lead = leads_it(reading_round, person, by_right=by_right)
        return RoundView(
            reading_round=reading_round,
            visibility=seen,
            judged=judged_units(current, {index: each.units for index, each in found.items()}),
            units={index: unit_counts(each) for index, each in found.items()},
            parts={i: _part(item, sources) for i, item in enumerate(reading_round.items, start=1)},
            erased=erased,
            may_delete=lead and not await self._judged(round_id, verdicts),
            by_right=by_right,
        )

    async def item(
        self, round_id: str, person: str, item: int, classes: UnitClasses, *, by_right: bool = False
    ) -> ItemView:
        reading_round, seen = await self._seen(round_id, person, by_right=by_right)
        selected = readable_item(reading_round, person, item, by_right=by_right)
        sources = await self._sources([selected])
        digests = self._digests(reading_round.project_id, selected, sources)
        only = None if seen is Visibility.ALL else person
        records = self._context.records
        verdicts = [
            v for v in await records.reading_verdicts.list_for(round_id, only) if v.item == item
        ]
        readings = [r for r in await records.readings.list_for(round_id, only) if r.item == item]
        offered = await self._offers(reading_round, selected, sources, classes)
        return ItemView(
            reading_round=reading_round,
            item=item,
            verdicts=tuple(current_verdicts(verdicts, {item: digests})),
            readings=tuple(readings),
            applying=offered.whole,
            parts=offered.parts,
            units=offered.units,
        )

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
        sources = await self._sources([selected])
        digests = self._digests(reading_round.project_id, selected, sources)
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
        reading_round, _ = await self._seen(round_id, person, by_right=by_right)
        done = closed(reading_round, person, self._context.now(), by_right=by_right)
        if not await self._context.records.reading_rounds.close(done):
            # Closed meanwhile: the state machine refuses it as it is now.
            closed(await self._round(round_id), person, done.opened_at, by_right=by_right)
        return done

    async def change_people(
        self,
        round_id: str,
        person: str,
        leads: Sequence[str],
        readers: Sequence[Sequence[str]],
        *,
        by_right: bool = False,
    ) -> ReadingRound:
        """A lead sets the round's leads and each document's readers. A reader taken off keeps
        their verdicts and comments in the round's record; they no longer read it there."""
        reading_round, _ = await self._seen(round_id, person, by_right=by_right)
        changed = with_people(reading_round, person, leads, readers, by_right=by_right)
        records = self._context.records.reading_rounds
        if not await records.set_people(changed, reading_round.state):
            # Changed meanwhile: the rules again on the round as it is now, then once more.
            now = await self._round(round_id)
            changed = with_people(now, person, leads, readers, by_right=by_right)
            if not await records.set_people(changed, now.state):
                raise _changed_meanwhile()
        return changed

    async def delete(self, round_id: str, person: str, *, by_right: bool = False) -> None:
        """A lead deletes a round that holds no verdict and no comment; the record of who did
        and when stays, and the round is gone for everyone."""
        reading_round, _ = await self._seen(round_id, person, by_right=by_right)
        verdicts = await self._context.records.reading_verdicts.list_for(round_id, None)
        judged = await self._judged(round_id, verdicts)
        now_at = self._context.now()
        gone = deleted(reading_round, person, now_at, judged=judged, by_right=by_right)
        records = self._context.records.reading_rounds
        if not await records.delete(gone, reading_round.state):
            # Changed meanwhile: the rules again on the round as it is now, then once more.
            now = await self._round(round_id)
            gone = deleted(now, person, now_at, judged=judged, by_right=by_right)
            if not await records.delete(gone, now.state):
                raise _changed_meanwhile()

    async def _judged(self, round_id: str, verdicts: Sequence[StatementVerdict]) -> bool:
        """Whether the round holds a verdict or a comment: then it is closed, never deleted.
        `verdicts` are all of the round's."""
        if verdicts:
            return True
        readings = await self._context.records.readings.list_for(round_id, None)
        return any(reading.missing for reading in readings)

    async def export(
        self, round_id: str, person: str, classes: UnitClasses, *, by_right: bool = False
    ) -> RoundExport:
        reading_round, _ = await self._seen(round_id, person, by_right=by_right)
        check_lead(reading_round, person, by_right=by_right)
        sources = await self._sources(reading_round.items)
        erased = _erased(reading_round, sources)
        statements = {
            index: self._statements(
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
        seen = visibility(reading_round, person, by_right=by_right)
        if seen is Visibility.NONE:
            raise round_not_found(round_id)
        return reading_round, seen

    async def _sources(
        self, items: Sequence[RoundItem | ItemRequest]
    ) -> dict[ResultKey, ExtractionFacts]:
        keys = [ResultKey.parse(source) for item in items for source in item.sources]
        found = await self._context.records.extractions.find_many(keys)
        return {record.facts.key: record.facts for record in found}

    def _round_digests(
        self, reading_round: ReadingRound, sources: Mapping[ResultKey, ExtractionFacts]
    ) -> tuple[dict[int, dict[int, str]], frozenset[int]]:
        """Every item's statement digests, and the items whose result was erased, from one read."""
        erased = _erased(reading_round, sources)
        digests = {
            index: self._digests(reading_round.project_id, item, sources)
            for index, item in enumerate(reading_round.items, start=1)
            if index not in erased
        }
        return digests, erased

    def _item(
        self,
        project_id: str,
        request: ItemRequest,
        sources: Mapping[ResultKey, ExtractionFacts],
        annotators: tuple[str, ...],
    ) -> RoundItem:
        """The item, its document checked: a result's own, or the one it has if none is named;
        an assembled vita names its document, and its parts are checked as it is read."""
        document = request.document
        if request.assembled:
            # Check before admission. Existing rounds retain their recorded export history.
            keys = (ResultKey.parse(s) for s in request.sources)
            self._accepted_data.check_vita_parts(
                [self._instance(project_id, key, sources)[1] for key in keys]
            )
        else:
            facts, _ = self._instance(project_id, ResultKey.parse(request.sources[0]), sources)
            own = facts.documents or (facts.document,)
            document = document or (own[0] if len(own) == 1 else None)
            if document not in own:
                raise DmwError(ErrorCode.INVALID_VALUE, "Name the result's document to read.")
        if document is None:
            raise DmwError(ErrorCode.INVALID_VALUE, "An assembled vita names its document.")
        return RoundItem(
            document=document,
            sources=request.sources,
            assembled=request.assembled,
            readers=request.readers or annotators,
        )

    @staticmethod
    def _instance(
        project_id: str, source: ResultKey, sources: Mapping[ResultKey, ExtractionFacts]
    ) -> tuple[ExtractionFacts, InstanceDataFacts]:
        facts = sources.get(source)
        if facts is None or facts.project_id != project_id or facts.instance_data is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No result of instance data in this project has this key.",
                details={"resource_kind": "extraction", "extraction": str(source)},
            )
        return facts, facts.instance_data

    def _digests(
        self, project_id: str, item: RoundItem, sources: Mapping[ResultKey, ExtractionFacts]
    ) -> dict[int, str]:
        """Each statement's digest as its result recorded it, as the round opened on it."""
        _, numbered = self._numbered(project_id, item, sources, named=False)
        return {number: statement_digest(statement) for number, statement in numbered.items()}

    def _numbered(
        self,
        project_id: str,
        item: RoundItem,
        sources: Mapping[ResultKey, ExtractionFacts],
        *,
        named: bool = True,
    ) -> tuple[InstanceDataFacts, dict[int, RecordedStatement]]:
        """The item's instance data, and its statements on the document numbered as its regest
        view numbers them; `named`, with the IRIs the view shows (Q-118), a part's key."""
        keys = (ResultKey.parse(source) for source in item.sources)
        parts = [(key, self._instance(project_id, key, sources)[1]) for key in keys]
        document = VersionRef.parse(item.document)
        if item.assembled:
            instance = self._accepted_data.vita_instance(parts, document)
        else:
            instance = self._accepted_data.named_result(*parts[0]) if named else parts[0][1]
        return instance, {
            number: statement
            for number, statement in enumerate(instance.statements, start=1)
            if statement.evidence_on(document)
        }

    def _statements(
        self,
        project_id: str,
        item: RoundItem,
        sources: Mapping[ResultKey, ExtractionFacts],
        units: Mapping[int, ReadingUnit],
    ) -> dict[int, RoundStatement]:
        """By statement number, its digest as recorded (a verdict's key, `_digests`), the IRIs it
        names and types as the view shows them (a part's key), its passages and its unit."""
        _, numbered = self._numbered(project_id, item, sources)
        digests = self._digests(project_id, item, sources)
        document = VersionRef.parse(item.document)
        return {
            number: round_statement(statement, digests[number], document, units.get(number, ""))
            for number, statement in numbered.items()
        }

    async def _offers(
        self,
        reading_round: ReadingRound,
        item: RoundItem,
        sources: Mapping[ResultKey, ExtractionFacts],
        classes: UnitClasses,
    ) -> Offers:
        instance, numbered = self._numbered(reading_round.project_id, item, sources)
        terms = await classes.label_terms(reading_round.error_types.label_list)
        parents = await classes.class_parents(instance.model) if any(terms.values()) else {}
        return offers(
            {number: statement_triples(statement) for number, statement in numbered.items()},
            terms,
            lambda kind: ancestors(kind, parents),
            await classes.unit_shapes(instance.model),
            self._context.mapping_for(reading_round.project_id).terms.assertion_class,
        )


def _changed_meanwhile() -> DmwError:
    return DmwError(
        ErrorCode.ILLEGAL_STATE_TRANSITION, "The round changed meanwhile. Reload it and try again."
    )


def _part(item: RoundItem, sources: Mapping[ResultKey, ExtractionFacts]) -> str:
    """What the item reads: the segment of its document its one result's Run was about, as a
    regest is read in its vita; else the whole document (an assembled vita, or no such Run)."""
    facts = None if item.assembled else sources.get(ResultKey.parse(item.sources[0]))
    if facts is not None and isinstance(facts.generation, AgentGeneration):
        subject = facts.generation.subject or ""
        document, separator, _ = subject.partition(SEGMENT_SEPARATOR)
        if separator and document == item.document:
            return subject
    return item.document


def _erased(
    reading_round: ReadingRound, sources: Mapping[ResultKey, ExtractionFacts]
) -> frozenset[int]:
    """The items a result of which was erased since the round opened."""
    return frozenset(
        index
        for index, item in enumerate(reading_round.items, start=1)
        if any(ResultKey.parse(source) not in sources for source in item.sources)
    )
