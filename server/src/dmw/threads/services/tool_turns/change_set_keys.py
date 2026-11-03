"""The client keys a tool step's change sets are written under (G-C1, G2): module B returns
what a key already wrote, so a step's rerun or a recovery after a stop finds its own change
set again instead of writing a second one."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.digests import sha256_digest

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId

MAXIMUM_CLIENT_KEY: Final = 200
"""Module B's bound on a proposal's client key (`ProjectChangeSetService.propose`)."""


def step_change_set_key(thread_id: ThreadId, step_key: str, output: str) -> str:
    """The client key of the change set a step's `change_set` output opens: one per Run, step
    and output, so the step's rerun, a talk or a send-back, finds it again (G2)."""
    key = f"tool-step:{thread_id}:{step_key}:{output}"
    if len(key) <= MAXIMUM_CLIENT_KEY:
        return key
    return f"tool-step:{thread_id}:{sha256_digest(f'{step_key}:{output}'.encode())}"
