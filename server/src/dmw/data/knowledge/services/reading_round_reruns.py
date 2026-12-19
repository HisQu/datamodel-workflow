"""A reader's missing items sent to the round's lead, and the lead's reruns of them (the owner,
15 Dec: "They send a message to the text field, that gets staged, the admin take that and rerun
it on their connector"). The items stay in the reader's reading (`ReadingRounds.save_reading`);
sending stages them, reaching no agent. The lead's rerun is a fork of the Run that made the
item's result, hosted by the lead, which module C makes at the route; here is what it starts
from, its record on the round, and the result it brought back, which the round serves to the
reader who sent the items and to the lead alone."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.data.knowledge.domain.reading_rounds import (
    RoundRerun,
    StagedReading,
    Visibility,
    check_lead,
    check_writable,
    leads_it,
    readable_item,
    rerun_of,
    round_not_found,
    visibility,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId
from dmw.kernel.refs import ResultKey

if TYPE_CHECKING:
    from dmw.data.knowledge.domain.reading_rounds import ReadingRound
    from dmw.data.knowledge.services.context import KnowledgeContext


@dataclass(frozen=True, slots=True)
class RerunStart:
    """What the lead reruns: the reader's staged items, and the result whose Run is forked: the
    item's own, or the result the reader's latest rerun brought back, so one line continues."""

    staged: StagedReading
    source: ResultKey


@dataclass(frozen=True, slots=True)
class ReturnedRerun:
    rerun: RoundRerun
    result: ResultKey | None
    """The newest result of instance data the rerun's Run recorded; none while it works."""


@dataclass(frozen=True, slots=True)
class ItemReruns:
    """One item's sent items and reruns as one person reads them: a reader their own, the lead
    every reader's. Another reader's never, even once a round closes: a rerun is the lead's Run."""

    staged: tuple[StagedReading, ...]
    reruns: tuple[ReturnedRerun, ...]


@final
class RoundReruns:
    __slots__ = ("_context",)

    def __init__(self, context: KnowledgeContext) -> None:
        self._context = context

    async def stage(self, round_id: str, reader: str, item: int) -> StagedReading:
        """Send the reader's missing items of the item as they are now; sent again, they wait
        anew."""
        reading_round = await self._round(round_id)
        check_writable(reading_round, reader, item)
        readings = await self._context.records.readings.list_for(round_id, reader)
        if not any(reading.item == item and reading.missing for reading in readings):
            raise DmwError(ErrorCode.INVALID_VALUE, "Write what is wrong or missing first.")
        staged = StagedReading(
            round_id=round_id, annotator=reader, item=item, staged_at=self._context.now()
        )
        await self._context.records.staged_readings.store(staged)
        return staged

    async def withdraw(self, round_id: str, reader: str, item: int) -> None:
        """Take sent items back while the lead has not taken them."""
        reading_round = await self._round(round_id)
        check_writable(reading_round, reader, item)
        staged = await self._staged(round_id, reader, item)
        if staged is None:
            return
        if rerun_of(reading_round, staged) is not None:
            raise DmwError(ErrorCode.ILLEGAL_STATE_TRANSITION, "The lead has taken them already.")
        await self._context.records.staged_readings.remove(staged)

    async def start(
        self, round_id: str, lead: str, item: int, reader: str, *, by_right: bool = False
    ) -> RerunStart:
        """What the lead's rerun of a reader's sent items starts from; refused, with why, before
        anything is forked."""
        reading_round = await self._lead_round(round_id, lead, by_right=by_right)
        selected = readable_item(reading_round, lead, item, by_right=by_right)
        if selected.assembled:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "This vita is read from several Runs' results; no one Run can annotate it again.",
            )
        staged = await self._staged(round_id, reader, item)
        if staged is None:
            raise DmwError(ErrorCode.INVALID_VALUE, "This reader has sent nothing to rerun.")
        if rerun_of(reading_round, staged) is not None:
            raise DmwError(ErrorCode.ILLEGAL_STATE_TRANSITION, "These items were rerun already.")
        earlier = [r for r in reading_round.reruns if (r.item, r.reader) == (item, reader)]
        if not earlier:
            return RerunStart(staged=staged, source=ResultKey.parse(selected.sources[0]))
        returned = await self._returned(reading_round, earlier[-1:])
        if returned[0].result is None:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "The last rerun has not annotated again yet; rerun once it has.",
            )
        return RerunStart(staged=staged, source=returned[0].result)

    async def record(
        self, round_id: str, lead: str, rerun: RoundRerun, *, by_right: bool = False
    ) -> None:
        """The lead's rerun, once its fork exists; it takes the staged items it names."""
        await self._lead_round(round_id, lead, by_right=by_right)
        if not await self._context.records.reading_rounds.add_rerun(round_id, rerun):
            raise DmwError(ErrorCode.ILLEGAL_STATE_TRANSITION, "These items were rerun already.")

    async def of_item(
        self, round_id: str, person: str, item: int, *, by_right: bool = False
    ) -> ItemReruns:
        reading_round = await self._round(round_id)
        lead = leads_it(reading_round, person, by_right=by_right)
        if visibility(reading_round, person, by_right=by_right) is Visibility.NONE:
            raise round_not_found(round_id)
        readable_item(reading_round, person, item, by_right=by_right)
        staged = [
            s
            for s in await self._context.records.staged_readings.list_for(
                round_id, None if lead else person
            )
            if s.item == item
        ]
        reruns = [
            r for r in reading_round.reruns if r.item == item and (lead or r.reader == person)
        ]
        return ItemReruns(
            staged=tuple(staged), reruns=tuple(await self._returned(reading_round, reruns))
        )

    async def _returned(
        self, reading_round: ReadingRound, reruns: list[RoundRerun]
    ) -> list[ReturnedRerun]:
        """Each rerun with the newest result of instance data its Run recorded; the fork copies
        no result, so any is the rerun's own."""
        found = await self._context.records.extractions.list_of_threads(
            ProjectId.parse(reading_round.project_id),
            [ThreadId.parse(rerun.run) for rerun in reruns],
        )
        newest = {
            str(record.facts.key.thread_id): record.facts.key
            for record in found
            if record.facts.instance_data is not None
        }
        return [ReturnedRerun(rerun, newest.get(rerun.run)) for rerun in reruns]

    async def _round(self, round_id: str) -> ReadingRound:
        reading_round = await self._context.records.reading_rounds.find(round_id)
        if reading_round is None:
            raise round_not_found(round_id)
        return reading_round

    async def _lead_round(self, round_id: str, lead: str, *, by_right: bool) -> ReadingRound:
        reading_round = await self._round(round_id)
        if visibility(reading_round, lead, by_right=by_right) is Visibility.NONE:
            raise round_not_found(round_id)
        check_lead(reading_round, lead, by_right=by_right)
        return reading_round

    async def _staged(self, round_id: str, reader: str, item: int) -> StagedReading | None:
        sent = await self._context.records.staged_readings.list_for(round_id, reader)
        return next((staged for staged in sent if staged.item == item), None)
