"""A reading round's documents read from the recorded results they name (`reading_rounds.py`):
each checked as it enters a round, and its statements, their numbers and digests as the document
view shows them."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from pydantic import ValidationError

from dmw.data.knowledge.domain.facts import AgentGeneration
from dmw.data.knowledge.domain.reading_round_export import RoundStatement, round_statement
from dmw.data.knowledge.domain.reading_rounds import RoundItem, invalid_round, statement_digest
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import SEGMENT_SEPARATOR, ResultKey, VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.data.knowledge.domain.facts import (
        ExtractionFacts,
        InstanceDataFacts,
        RecordedStatement,
    )
    from dmw.data.knowledge.domain.reading_rounds import ReadingRound
    from dmw.data.knowledge.domain.reading_units import ReadingUnit
    from dmw.data.knowledge.services.accepted_data import AcceptedData
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.data.knowledge.services.reading_round_values import ItemRequest


@final
class RoundDocuments:
    __slots__ = ("_accepted_data", "_context")

    def __init__(self, context: KnowledgeContext, accepted_data: AcceptedData) -> None:
        self._context = context
        self._accepted_data = accepted_data

    async def sources(
        self, items: Sequence[RoundItem | ItemRequest]
    ) -> dict[ResultKey, ExtractionFacts]:
        keys = [ResultKey.parse(source) for item in items for source in item.sources]
        found = await self._context.records.extractions.find_many(keys)
        return {record.facts.key: record.facts for record in found}

    def admitted(
        self,
        project_id: str,
        requests: Sequence[ItemRequest],
        sources: Mapping[ResultKey, ExtractionFacts],
        annotators: tuple[str, ...],
    ) -> tuple[RoundItem, ...]:
        """The documents a round takes, each readable as its results stand; one that names no
        readers is read by `annotators`."""
        try:
            items = tuple(self._item(project_id, each, sources, annotators) for each in requests)
        except ValidationError as refused:
            raise invalid_round(refused) from refused
        for item in items:
            self.digests(project_id, item, sources)
        return items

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

    def digests(
        self, project_id: str, item: RoundItem, sources: Mapping[ResultKey, ExtractionFacts]
    ) -> dict[int, str]:
        """Each statement's digest as its result recorded it, as the round opened on it."""
        _, numbered = self.numbered(project_id, item, sources, named=False)
        return {number: statement_digest(statement) for number, statement in numbered.items()}

    def numbered(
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

    def statements(
        self,
        project_id: str,
        item: RoundItem,
        sources: Mapping[ResultKey, ExtractionFacts],
        units: Mapping[int, ReadingUnit],
    ) -> dict[int, RoundStatement]:
        """By statement number, its digest as recorded (a verdict's key, `digests`), the IRIs it
        names and types as the view shows them (a part's key), its passages and its unit."""
        _, numbered = self.numbered(project_id, item, sources)
        digests = self.digests(project_id, item, sources)
        document = VersionRef.parse(item.document)
        return {
            number: round_statement(statement, digests[number], document, units.get(number, ""))
            for number, statement in numbered.items()
        }


def part_read(item: RoundItem, sources: Mapping[ResultKey, ExtractionFacts]) -> str:
    """What the item reads: the segment of its document its one result's Run was about, as a
    regest is read in its vita; else the whole document (an assembled vita, or no such Run)."""
    facts = None if item.assembled else sources.get(ResultKey.parse(item.sources[0]))
    if facts is not None and isinstance(facts.generation, AgentGeneration):
        subject = facts.generation.subject or ""
        document, separator, _ = subject.partition(SEGMENT_SEPARATOR)
        if separator and document == item.document:
            return subject
    return item.document


def erased_items(
    reading_round: ReadingRound, sources: Mapping[ResultKey, ExtractionFacts]
) -> frozenset[int]:
    """The items a result of which was erased since the round opened."""
    return frozenset(
        index
        for index, item in enumerate(reading_round.items, start=1)
        if any(ResultKey.parse(source) not in sources for source in item.sources)
    )
