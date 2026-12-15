"""Reading rounds (`domain/reading_rounds.py`): opened by a lead over exact results, judged
statement by statement by its annotators, blind until the lead closes it, then exported.
The statements and their digests are module D's, read from the recorded results; the web app
never sends a digest. Who may open a round is module A's check, at the route."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, final

from pydantic import ValidationError

from dmw.content.public.project import ancestors
from dmw.data.knowledge.domain.facts import AgentGeneration
from dmw.data.knowledge.domain.reading_rounds import (
    DocumentReading,
    ReadingRound,
    ReadingRoundId,
    RoundExport,
    RoundItem,
    RoundState,
    RoundStatement,
    StatementVerdict,
    Verdict,
    Visibility,
    applying_error_types,
    check_missing,
    check_verdict,
    check_writable,
    closed,
    current_verdicts,
    judged_by,
    part_error_types,
    round_export,
    round_not_found,
    statement_digest,
    visibility,
)
from dmw.data.knowledge.graphs.ntriples import read_ntriples
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.rdf import Iri
from dmw.kernel.rdf_vocabularies import RDF_TYPE
from dmw.kernel.refs import SEGMENT_SEPARATOR, ResultKey, VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.public.project import ClassParents
    from dmw.data.knowledge.domain.facts import (
        ExtractionFacts,
        InstanceDataFacts,
        RecordedStatement,
    )
    from dmw.data.knowledge.domain.reading_rounds import LabelChoice, MissingItem
    from dmw.data.knowledge.services.accepted_data import AcceptedData
    from dmw.data.knowledge.services.context import KnowledgeContext


class UnitClasses(Protocol):
    """What the round's error types attach to, read from the project's content (module B) by
    the caller: each label's ontology terms in a label list version, and a data-model version's
    class parents and the classes the view it binds lays out as evidence."""

    async def label_terms(self, label_list: str) -> Mapping[str, frozenset[str]]: ...

    async def class_parents(self, model: str) -> ClassParents: ...

    async def evidence_classes(self, model: str) -> frozenset[str]: ...


@dataclass(frozen=True, slots=True)
class ItemRequest:
    """A document to read in a new round: one result (its document named or, when it has
    one, its own), or a vita assembled from its parts' results."""

    sources: tuple[str, ...]
    document: str | None
    assembled: bool


@dataclass(frozen=True, slots=True)
class RoundOpening:
    title: str
    annotators: tuple[str, ...]
    items: tuple[ItemRequest, ...]
    error_types: LabelChoice
    comment_required_for: tuple[str, ...]
    slot_types: LabelChoice
    blind: bool


@dataclass(frozen=True, slots=True)
class RoundView:
    """A round as one person reads it: whose verdicts they see, and each item's progress."""

    reading_round: ReadingRound
    visibility: Visibility
    judged: dict[int, dict[str, int]]
    """By item and annotator: the statements judged, the reader's own or everyone's they see."""
    statements: dict[int, int]
    """By item: its statements now; none for an item whose result was erased."""
    parts: dict[int, str]
    """By item: what it reads, the segment its result's Run was about, else its document."""
    erased: frozenset[int]
    """The items a result of which was erased since the round opened."""


@dataclass(frozen=True, slots=True)
class ItemView:
    """One item of a round as one person reads it: the verdicts on its statements as they
    are now, and the readings, both as far as the person sees them."""

    reading_round: ReadingRound
    item: int
    verdicts: tuple[StatementVerdict, ...]
    readings: tuple[DocumentReading, ...]
    applying: dict[int, tuple[str, ...]]
    """By statement number: the error types that apply to it, in the list's order."""
    parts: dict[int, dict[str, tuple[str, ...]]]
    """By statement number: its parts an error may be reported on, by IRI, each with the error
    types that apply to it."""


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
            items = tuple(self._item(project_id, request, sources) for request in opening.items)
            reading_round = ReadingRound(
                round_id=str(ReadingRoundId.generate()),
                project_id=project_id,
                title=opening.title,
                lead=lead,
                annotators=opening.annotators,
                items=items,
                error_types=opening.error_types,
                comment_required_for=opening.comment_required_for,
                slot_types=opening.slot_types,
                blind=opening.blind,
                state=RoundState.OPEN,
                opened_at=self._context.now(),
            )
        except ValidationError as refused:
            problems = "; ".join(str(problem["msg"]) for problem in refused.errors())
            raise DmwError(
                ErrorCode.INVALID_VALUE, f"The round is not valid: {problems}"
            ) from refused
        for item in items:
            self._digests(project_id, item, sources)
        await self._context.records.reading_rounds.insert(reading_round)
        return reading_round

    async def of_person(self, project_id: str, person: str) -> list[ReadingRound]:
        return await self._context.records.reading_rounds.of_person(project_id, person)

    async def view(self, round_id: str, person: str) -> RoundView:
        reading_round, seen = await self._seen(round_id, person)
        verdicts = await self._context.records.reading_verdicts.list_for(
            round_id, None if seen is Visibility.ALL else person
        )
        sources = await self._sources(reading_round.items)
        digests, erased = self._round_digests(reading_round, sources)
        return RoundView(
            reading_round=reading_round,
            visibility=seen,
            judged=judged_by(current_verdicts(verdicts, digests, erased)),
            statements={index: len(numbers) for index, numbers in digests.items()},
            parts={i: _part(item, sources) for i, item in enumerate(reading_round.items, start=1)},
            erased=erased,
        )

    async def item(self, round_id: str, person: str, item: int, classes: UnitClasses) -> ItemView:
        reading_round, seen = await self._seen(round_id, person)
        if not 1 <= item <= len(reading_round.items):
            raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "The round has no such document.")
        selected = reading_round.items[item - 1]
        sources = await self._sources([selected])
        digests = self._digests(reading_round.project_id, selected, sources)
        only = None if seen is Visibility.ALL else person
        records = self._context.records
        verdicts = [
            v for v in await records.reading_verdicts.list_for(round_id, only) if v.item == item
        ]
        readings = [r for r in await records.readings.list_for(round_id, only) if r.item == item]
        applying, parts = await self._offers(reading_round, selected, sources, classes)
        return ItemView(
            reading_round=reading_round,
            item=item,
            verdicts=tuple(current_verdicts(verdicts, {item: digests})),
            readings=tuple(readings),
            applying=applying,
            parts=parts,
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
            whole, parts = await self._offers(reading_round, selected, sources, classes)
            if part is not None and part not in parts[number]:
                raise DmwError(ErrorCode.INVALID_VALUE, "No error is reported on this part.")
            applying = whole[number] if part is None else parts[number][part]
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

    async def close(self, round_id: str, person: str) -> ReadingRound:
        reading_round, _ = await self._seen(round_id, person)
        done = closed(reading_round, person, self._context.now())
        if not await self._context.records.reading_rounds.close(done):
            # Closed meanwhile: the state machine refuses it as it is now.
            closed(await self._round(round_id), person, done.opened_at)
        return done

    async def export(self, round_id: str, person: str) -> RoundExport:
        reading_round, _ = await self._seen(round_id, person)
        if person != reading_round.lead:
            raise DmwError(ErrorCode.PERMISSION_DENIED, "Only the round's lead exports it.")
        sources = await self._sources(reading_round.items)
        erased = _erased(reading_round, sources)
        statements = {
            index: self._statements(reading_round.project_id, item, sources)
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
        )

    async def _round(self, round_id: str) -> ReadingRound:
        reading_round = await self._context.records.reading_rounds.find(round_id)
        if reading_round is None:
            raise round_not_found(round_id)
        return reading_round

    async def _seen(self, round_id: str, person: str) -> tuple[ReadingRound, Visibility]:
        reading_round = await self._round(round_id)
        seen = visibility(reading_round, person)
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
        self, project_id: str, request: ItemRequest, sources: Mapping[ResultKey, ExtractionFacts]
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
        return RoundItem(document=document, sources=request.sources, assembled=request.assembled)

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
        self, project_id: str, item: RoundItem, sources: Mapping[ResultKey, ExtractionFacts]
    ) -> dict[int, RoundStatement]:
        """By statement number, its digest, the individuals it names and types, and its marked
        passages on the document."""
        _, numbered = self._numbered(project_id, item, sources)
        document = VersionRef.parse(item.document)
        return {
            number: _round_statement(statement, len(statement.evidence_on(document)))
            for number, statement in numbered.items()
        }

    async def _offers(
        self,
        reading_round: ReadingRound,
        item: RoundItem,
        sources: Mapping[ResultKey, ExtractionFacts],
        classes: UnitClasses,
    ) -> tuple[dict[int, tuple[str, ...]], dict[int, dict[str, tuple[str, ...]]]]:
        """By statement number, the error types that apply to it as a whole, and to each of its
        parts. Its parts are the subjects it types with a class the project's view lays out as
        evidence (a mention, an attestation), unless that is all it says: then it is the part.
        The statement's units are its other subjects' types, their superclasses in the data
        model, and the project's statement class; a part's are its own types and theirs."""
        instance, numbered = self._numbered(reading_round.project_id, item, sources)
        terms = await classes.label_terms(reading_round.error_types.label_list)
        if not any(terms.values()):
            return {number: tuple(terms) for number in numbered}, {n: {} for n in numbered}
        parents = await classes.class_parents(instance.model)
        evidence = await classes.evidence_classes(instance.model)
        statement_class = self._context.mapping_for(reading_round.project_id).terms.assertion_class
        typed = _types(instance.statements)
        whole: dict[int, tuple[str, ...]] = {}
        parts: dict[int, dict[str, tuple[str, ...]]] = {}
        for number, statement in numbered.items():
            kinds = {
                subject: _with_parents(typed.get(subject, set()), parents)
                for subject in {read_ntriples(line)[0].value for line in statement.triples}
            }
            evidenced = {subject for subject, kind in kinds.items() if kind & evidence}
            own = set() if evidenced == kinds.keys() else evidenced
            rest = frozenset().union(
                *(kind for subject, kind in kinds.items() if subject not in own)
            )
            whole[number] = applying_error_types(terms, rest | {statement_class})
            offered = {subject: part_error_types(terms, kinds[subject]) for subject in sorted(own)}
            parts[number] = {subject: keys for subject, keys in offered.items() if keys}
        return whole, parts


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


def _types(statements: Sequence[RecordedStatement]) -> dict[str, set[str]]:
    """Each individual's classes, as the document's statements type it."""
    found: dict[str, set[str]] = {}
    for statement in statements:
        for line in statement.triples:
            subject, predicate, value = read_ntriples(line)
            if predicate == RDF_TYPE and isinstance(value, Iri):
                found.setdefault(subject.value, set()).add(value.value)
    return found


def _with_parents(kinds: set[str], parents: ClassParents) -> frozenset[str]:
    return frozenset(kinds.union(*(ancestors(kind, parents) for kind in kinds)))


def _erased(
    reading_round: ReadingRound, sources: Mapping[ResultKey, ExtractionFacts]
) -> frozenset[int]:
    """The items a result of which was erased since the round opened."""
    return frozenset(
        index
        for index, item in enumerate(reading_round.items, start=1)
        if any(ResultKey.parse(source) not in sources for source in item.sources)
    )


def _round_statement(statement: RecordedStatement, passages: int) -> RoundStatement:
    names: set[str] = set()
    kinds: dict[str, set[str]] = {}
    for line in statement.triples:
        subject, predicate, value = read_ntriples(line)
        names.add(subject.value)
        if predicate == RDF_TYPE and isinstance(value, Iri):
            kinds.setdefault(subject.value, set()).add(value.value)
        elif isinstance(value, Iri):
            names.add(value.value)
    return RoundStatement(
        statement_digest(statement),
        frozenset(names),
        frozenset(kinds),
        passages,
        {individual: frozenset(classes) for individual, classes in kinds.items()},
    )
