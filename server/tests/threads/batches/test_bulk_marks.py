"""Spec: #100 (Sol r1 S4): one decision together is told apart from every other. Its mark is
the same for a retry of its request, whatever order the request lists its results in, and
differs for another selection or another batch under the same request key. Pure."""

from __future__ import annotations

from typing import Final

from dmw.kernel.ids import BatchId, ThreadId
from dmw.threads.batches.services.acceptances import bulk_mark
from dmw.threads.public.batches import ChosenAcceptance

BATCH: Final = BatchId.generate()
PAIR: Final = (ChosenAcceptance(ThreadId.generate(), 5), ChosenAcceptance(ThreadId.generate(), 5))
OTHER_PAIR: Final = (
    ChosenAcceptance(ThreadId.generate(), 5),
    ChosenAcceptance(ThreadId.generate(), 5),
)


def test_a_retry_keeps_the_mark_and_another_selection_gets_its_own() -> None:
    mark = bulk_mark(BATCH, PAIR, "bulk-1")

    assert bulk_mark(BATCH, PAIR[::-1], "bulk-1") == mark
    assert mark.size == len(PAIR)
    assert bulk_mark(BATCH, OTHER_PAIR, "bulk-1").bulk_id != mark.bulk_id
    assert bulk_mark(BatchId.generate(), PAIR, "bulk-1").bulk_id != mark.bulk_id
    assert bulk_mark(BATCH, PAIR, "bulk-2").bulk_id != mark.bulk_id
    later_request = (PAIR[0], ChosenAcceptance(PAIR[1].thread_id, 9))
    assert bulk_mark(BATCH, later_request, "bulk-1").bulk_id != mark.bulk_id
