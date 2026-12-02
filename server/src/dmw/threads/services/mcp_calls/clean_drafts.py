"""The draft each running turn last checked clean (threads.md T-3b, "A turn that reaches its
time limit"). A check or submission that finds no problem keeps the draft it read; one that
finds problems, or whose draft the connector refused to read, drops it. So when the turn's
time limit ends it, the draft its last check passed is still here to hand in, although the
connector has closed the turn's box.

In memory, as `ToolSupport`'s rate windows are: the MVP runs one server process. A server
restart in a turn loses it, and the turn then fails at its time limit as before; the draft
file stays in the box for the step's next turn."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, final

if TYPE_CHECKING:
    from dmw.kernel.ids import TurnId
    from dmw.kernel.refs import VersionRef
    from dmw.threads.services.output_checks.instance_data_drafts import InstanceDataDraft

FINISHED_TURNS_REMEMBERED: Final = 1024
"""How many finished turns a check that ends after its turn is refused for: such a check
keeps nothing, so the store holds running turns only."""


@dataclass(frozen=True, slots=True)
class CleanDraft:
    """A draft as its last check read and passed it, with the document the check named."""

    draft: InstanceDataDraft
    document: VersionRef | None
    recorded: bool = False
    """A submission recorded this very draft: handing it in again records nothing new."""


@final
class CleanDrafts:
    __slots__ = ("_by_turn", "_finished")

    def __init__(self) -> None:
        self._by_turn: dict[TurnId, CleanDraft] = {}
        self._finished: OrderedDict[TurnId, None] = OrderedDict()

    def checked(self, turn_id: TurnId, clean: CleanDraft | None) -> None:
        """A check's verdict on the turn's draft: `None` when it found problems."""
        if clean is None:
            self._by_turn.pop(turn_id, None)
        elif turn_id not in self._finished:
            self._by_turn[turn_id] = clean

    def recorded(self, turn_id: TurnId, draft: InstanceDataDraft) -> None:
        """The turn's submission recorded `draft`; a later check's draft stays unrecorded."""
        clean = self._by_turn.get(turn_id)
        if clean is not None and clean.draft.sha256 == draft.sha256:
            self._by_turn[turn_id] = replace(clean, recorded=True)

    def last(self, turn_id: TurnId) -> CleanDraft | None:
        return self._by_turn.get(turn_id)

    def forget(self, turn_id: TurnId) -> None:
        """The turn has its result."""
        self._by_turn.pop(turn_id, None)
        self._finished[turn_id] = None
        if len(self._finished) > FINISHED_TURNS_REMEMBERED:
            self._finished.popitem(last=False)
