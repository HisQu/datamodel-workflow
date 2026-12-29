"""The client keys a tool step's change sets are written under (G-C1, G2): module B returns
what a key already wrote, so a step's rerun or a recovery after a stop finds its own change
set again instead of writing a second one.

A step's commits carry its Run, step and output, then the turn (`step_commit_key`). The turn
lets a recovery find its own commit; the rest tells a rerun, which is still given the change
set at the head before the step's first revision, that the change set's head is the one its
own earlier revision left (`head_left_by_step`, Sol r1 S1). Module B's record keeps the last
keyed commit and the head it left, so a write by anyone after it shows.

The key also tells which origins name the entry that made the proposal (`producing_entry`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.public.project import ProjectItemKind
from dmw.kernel.digests import sha256_digest

if TYPE_CHECKING:
    from dmw.content.public.versioning import ChangeSetRecord
    from dmw.kernel.ids import ThreadId, TurnId
    from dmw.kernel.refs import ThreadEntryRef

MAXIMUM_CLIENT_KEY: Final = 200
"""Module B's bound on a client key (`ProjectChangeSetService.propose`)."""
_TURN_ROOM: Final = len("@") + 36
"""What a commit key adds to its step's part: `@` and the turn's ID, a UUID."""
_KEYS_OF_AN_OUTPUT: Final = ("tool-turn:", "annotation-set:", "annotation-chunk:")
"""How the keys start under which a tool step's output and annotation sets are proposed: the
origin cites the outputs themselves. A `tool-turn:` change set that cites what its run read
has no origin, as a run outside a step reads no entry."""


def producing_entry(record: ChangeSetRecord, kind: ProjectItemKind) -> ThreadEntryRef | None:
    """The one entry that made what the change set first proposed of this item kind, where its
    origin certainly names it (processes.md P-13); else `None`: several entries, the entries a
    tool read, those picked for a Workflow, or a key this module did not write. Without a key,
    an agent's proposal and a save as Workflow look alike, but a save never makes an artifact."""
    entries = () if record.origin is None else record.origin.thread_entries
    key = record.client_key
    certain = (
        kind is ProjectItemKind.ARTIFACT if key is None else key.startswith(_KEYS_OF_AN_OUTPUT)
    )
    return entries[0] if certain and len(entries) == 1 else None


def step_change_set_key(thread_id: ThreadId, step_key: str, output: str) -> str:
    """The client key of the change set a step's `change_set` output opens: one per Run, step
    and output, so the step's rerun, a talk or a send-back, finds it again (G2)."""
    return _step_part(thread_id, step_key, output, room=0)


def opened_change_set_key(
    thread_id: ThreadId, step_key: str | None, output: str, turn_id: TurnId
) -> str:
    """The client key of a change set a tool turn opens: its step's (`step_change_set_key`),
    or, outside a step, its turn's and output's."""
    if step_key is None:
        return f"tool-turn:{turn_id}:{output}"
    return step_change_set_key(thread_id, step_key, output)


def commit_key(thread_id: ThreadId, step_key: str | None, output: str, turn_id: TurnId) -> str:
    """The client key of a tool turn's commit on a change set: a step's carries its Run, step
    and output before the turn; a run outside a step has its turn and output only."""
    if step_key is None:
        return f"tool-turn:{turn_id}:{output}"
    return f"{_step_part(thread_id, step_key, output, room=_TURN_ROOM)}@{turn_id}"


def head_left_by_step(
    record: ChangeSetRecord, thread_id: ThreadId, step_key: str, output: str
) -> str | None:
    """The head the change set's last keyed commit left, if that commit is a revision this
    step made in this Run, by any of its turns; else `None`."""
    part = _step_part(thread_id, step_key, output, room=_TURN_ROOM)
    commit = record.last_keyed_commit
    if commit is None or not commit.client_key.startswith(f"{part}@"):
        return None
    return str(commit.head)


def _step_part(thread_id: ThreadId, step_key: str, output: str, *, room: int) -> str:
    """`tool-step:` with this Run's step and output: readable while a key with `room` more
    characters stays within module B's bound, else with the step and output as a digest."""
    key = f"tool-step:{thread_id}:{step_key}:{output}"
    if len(key) + room <= MAXIMUM_CLIENT_KEY:
        return key
    return f"tool-step:{thread_id}:{sha256_digest(f'{step_key}:{output}'.encode())}"
