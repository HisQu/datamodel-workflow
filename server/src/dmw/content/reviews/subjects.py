"""A change set's review subject: the one Thread step whose answers decide it (ADR-0026-D3).

Exactly one review step decides a change set. The first one asked for it claims it; any
other Thread, a fork included, shows that step read-only, so merge authority and its
effects are never duplicated. Module B keeps the record; module C names the Thread and
step, which B stores without reading.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import ChangeSetId, ThreadId


@dataclass(frozen=True, slots=True)
class ReviewSubject:
    change_set_id: ChangeSetId
    thread_id: ThreadId
    step_key: str
    claimed_at: datetime

    def is_step(self, thread_id: ThreadId, step_key: str) -> bool:
        return self.thread_id == thread_id and self.step_key == step_key
