"""The draft each running turn last checked clean (threads.md T-3b, "A turn that reaches its
time limit"). A check or submission that finds no problem keeps the draft it read; one that
finds problems drops it. So when the turn's time limit ends it, the draft its last check
passed is still here to hand in, although the connector has closed the turn's box.

In memory, as `ToolSupport`'s rate windows are: the MVP runs one server process. A server
restart in a turn loses it, and the turn then fails at its time limit as before."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from dmw.kernel.ids import TurnId
    from dmw.kernel.refs import VersionRef
    from dmw.threads.services.output_checks.instance_data_drafts import InstanceDataDraft


@dataclass(frozen=True, slots=True)
class CleanDraft:
    """A draft as its last check read and passed it, with the document the check named."""

    draft: InstanceDataDraft
    document: VersionRef | None
    recorded: bool = False
    """A submission recorded this very draft: handing it in again records nothing new."""


@final
class CleanDrafts:
    __slots__ = ("_by_turn",)

    def __init__(self) -> None:
        self._by_turn: dict[TurnId, CleanDraft] = {}

    def checked(self, turn_id: TurnId, clean: CleanDraft | None) -> None:
        """A check's verdict on the turn's draft: `None` when it found problems."""
        if clean is None:
            self._by_turn.pop(turn_id, None)
        else:
            self._by_turn[turn_id] = clean

    def recorded(self, turn_id: TurnId) -> None:
        """The turn's submission recorded the draft its check just passed."""
        clean = self._by_turn.get(turn_id)
        if clean is not None:
            self._by_turn[turn_id] = CleanDraft(clean.draft, clean.document, recorded=True)

    def last(self, turn_id: TurnId) -> CleanDraft | None:
        return self._by_turn.get(turn_id)

    def forget(self, turn_id: TurnId) -> None:
        """The turn has its result."""
        self._by_turn.pop(turn_id, None)
