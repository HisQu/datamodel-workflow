"""Writing a person's placement of a Thread: decided from the row as read, and written only over
that row. The person's own moves and auto-settle both write through here."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, overload

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.kernel.ids import UserId
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.domain.placements import ThreadPlacement
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.thread_records import ThreadRecord


@dataclass(frozen=True, slots=True)
class WrittenPlacement:
    read: ThreadPlacement
    """The placement as read before the write."""
    placement: ThreadPlacement
    """As written."""


class PlacementChangedError(DmwError):
    """Another write changed the placement twice while it was decided: the person tries again."""

    def __init__(self) -> None:
        super().__init__(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "The Thread's place in your list changed meanwhile. Try again.",
            details={"state_machine": "placement"},
        )


@overload
async def write_placement(
    storage: ThreadsStorage,
    user_id: UserId,
    thread: ThreadRecord,
    decide: Callable[[ThreadPlacement], ThreadPlacement],
) -> WrittenPlacement: ...


@overload
async def write_placement(
    storage: ThreadsStorage,
    user_id: UserId,
    thread: ThreadRecord,
    decide: Callable[[ThreadPlacement], ThreadPlacement | None],
) -> WrittenPlacement | None: ...


async def write_placement(
    storage: ThreadsStorage,
    user_id: UserId,
    thread: ThreadRecord,
    decide: Callable[[ThreadPlacement], ThreadPlacement | None],
) -> WrittenPlacement | None:
    """Read the person's placement of the Thread, `decide` what it becomes, and write that
    in its place unless another write (a wake) changed it meanwhile; then read again and
    decide anew, once (a lost update otherwise, Sol r5). `None` when `decide` leaves it."""
    repository = storage.placements
    for _attempt in range(2):
        current = await repository.find(user_id, thread.thread_id)
        placement = decide(current)
        if placement is None:
            return None
        if await repository.save(user_id, thread.project_id, placement, replacing=current):
            return WrittenPlacement(read=current, placement=placement)
    raise PlacementChangedError


async def turn_awaits_approval(storage: ThreadsStorage, view: PathView) -> bool:
    """Whether the Thread's open turn waits for its tool's approval on the host's PC."""
    if view.open_turn is None:
        return False
    turn = await storage.turns.find(TurnId.parse(view.open_turn.turn_id))
    return turn is not None and turn.awaiting_approval
