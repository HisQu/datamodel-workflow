"""The durable identity of a batch's work (architecture audit RC-1).

An item's attempt has one key, `(batch, item index, attempt)`. It is the creation key of
the item's child Thread, so starting an attempt twice (a retry after a crash, two server
tasks) finds the Thread the first start made instead of making another. Inside that
Thread the runner requests each step once by a conditional append on the log (threads.md
T-7), and the connector accepts each turn ID once (T-11, CN-12). So the key of every paid
call is `(batch, item, step, attempt)`: a resumed batch reaches the same Thread, the same
step progress and the same turn IDs, and never asks for a finished call again. A new
attempt is a new Thread, so it is a new call only when someone asked for it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from dmw.kernel.ids import BatchId

CREATION_KEY_PREFIX: Final = "batch:"


@dataclass(frozen=True, slots=True)
class BatchItemKey:
    batch_id: BatchId
    index: int
    """The item's place in the batch's resolved scope, from 0."""

    @property
    def record_id(self) -> str:
        return f"{self.batch_id}#{self.index}"

    def attempt(self, attempt: int) -> BatchAttemptKey:
        return BatchAttemptKey(item=self, attempt=attempt)


@dataclass(frozen=True, slots=True)
class BatchAttemptKey:
    item: BatchItemKey
    attempt: int
    """1 for the first run; each retry adds one."""

    @property
    def thread_creation_key(self) -> str:
        """The child Thread's creation key: one Thread per attempt, whoever starts it."""
        return f"{CREATION_KEY_PREFIX}{self.item.batch_id}:{self.item.index}:{self.attempt}"

    def turn_key(self, step_key: str) -> str:
        """How a step's turn of this attempt is named in progress views and logs."""
        return f"{self.thread_creation_key}:{step_key}"
