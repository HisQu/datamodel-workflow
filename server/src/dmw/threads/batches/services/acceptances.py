"""A batch's results waiting at their acceptance steps, decided together (#100, #180; built
provisionally, awaiting acceptance): one curator's answer, given to each chosen item's own
acceptance step and marked with one `BulkMark` (the orchestrator's decision of 19 Nov, on
Johannes's delegation of 15:27). Each answer is the step's own
(`Conversation.record_human_input`): under its Run's lock, by the step's rules and module D's
`bulk_refusal`, so a result that may no longer go with the others stays open and says why.

Recovery: each answer carries the key the result's own screen gives it (`answer_key`), so a
retry from either screen, also after a reload, finds what an interrupted one wrote. Module D
writes the decision first, then the Run's answer is appended; the retry appends only the
missing answer, to the decision as it was written, and module D's retry closes nothing for
it (`Extractions.decide`).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from http import HTTPStatus
from typing import TYPE_CHECKING, Final, final

from dmw.data import BulkMark
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.batches.domain.states import BatchItemState

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import BatchId, ThreadId, UserId
    from dmw.threads.batches.persistence.items import BatchItemRecord
    from dmw.threads.batches.persistence.storage import BatchStorage
    from dmw.threads.services.thread_actions.conversation import Conversation

BULK_MINIMUM: Final = 2
"""A decision together decides two results or more; one is decided on its own."""


def bulk_mark(batch_id: BatchId, chosen: Sequence[ChosenAcceptance], request_key: str) -> BulkMark:
    """The mark of one decision together: its request's key bound to the batch and the chosen
    steps, so a retry of the request keeps it and another selection under the same key gets
    its own (Sol r1 S4)."""
    parts = [
        request_key,
        str(batch_id),
        *sorted(f"{c.thread_id}:{c.request_entry}" for c in chosen),
    ]
    digest = hashlib.sha256("\n".join(parts).encode()).hexdigest()[:32]
    return BulkMark(bulk_id=digest, size=len(chosen))


def answer_key(request_entry: int, choice: str) -> str:
    """The key of a result's answer, as the result's own screen gives it (ResultDecision.tsx)."""
    return f"result-{request_entry}-{choice}"


@dataclass(frozen=True, slots=True)
class ChosenAcceptance:
    """One waiting acceptance step the curator chose: its Run and its request."""

    thread_id: ThreadId
    request_entry: int


@dataclass(frozen=True, slots=True)
class LeftOpen:
    chosen: ChosenAcceptance
    refusal: DmwError
    """Why its step refused the answer; the result waits for its own decision."""


@dataclass(frozen=True, slots=True)
class BulkOutcome:
    decided: int
    left_open: tuple[LeftOpen, ...]


@final
class BatchAcceptances:
    __slots__ = ("_conversation", "_storage")

    def __init__(self, storage: BatchStorage, conversation: Conversation) -> None:
        self._storage = storage
        self._conversation = conversation

    async def waiting_items(self, batch_id: BatchId) -> tuple[BatchItemRecord, ...]:
        """Its items whose Runs wait for a person, in item order."""
        return tuple(
            item
            for item in await self._items(batch_id)
            if item.state is BatchItemState.WAITING_FOR_HUMAN and item.thread_id is not None
        )

    async def decide_together(  # noqa: PLR0913 - keyword-only facts of one decision
        self,
        batch_id: BatchId,
        chosen: Sequence[ChosenAcceptance],
        *,
        choice: str,
        comment: str | None,
        actor: UserId,
        request_key: str,
    ) -> BulkOutcome:
        """Give `choice` to each chosen step of this batch's Runs, as one decision."""
        if len(chosen) < BULK_MINIMUM or len(set(chosen)) != len(chosen):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A decision together names two or more different waiting results.",
                details={"field": "results"},
            )
        runs = {item.thread_id for item in await self._items(batch_id)}
        if outside := [str(each.thread_id) for each in chosen if each.thread_id not in runs]:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "A chosen Run is no item of the batch.",
                details={"resource_kind": "thread", "id": outside[0]},
            )
        bulk = bulk_mark(batch_id, chosen, request_key)
        decided = 0
        left_open: list[LeftOpen] = []
        for each in chosen:
            try:
                await self._conversation.record_human_input(
                    each.thread_id,
                    answers_entry=each.request_entry,
                    comment=comment,
                    choice=choice,
                    result=None,
                    client_key=answer_key(each.request_entry, choice),
                    actor=actor,
                    bulk=bulk,
                )
            except DmwError as error:
                if error.code.http_status >= HTTPStatus.INTERNAL_SERVER_ERROR:
                    raise
                left_open.append(LeftOpen(each, error))
            else:
                decided += 1
        return BulkOutcome(decided=decided, left_open=tuple(left_open))

    async def _items(self, batch_id: BatchId) -> list[BatchItemRecord]:
        if await self._storage.batches.find(batch_id) is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No batch has this ID.",
                details={"resource_kind": "batch", "id": str(batch_id)},
            )
        return await self._storage.items.all_of(batch_id)
