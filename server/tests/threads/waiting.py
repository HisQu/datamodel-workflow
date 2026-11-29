"""Condition waits for Thread tests, including database work under the full gate's load."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

from dmw.kernel.ids import TurnId

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterable

    from dmw.threads import TurnRecord, TurnState
    from tests.threads.support import World

CONDITION_TIMEOUT_SECONDS: Final = 60.0
"""A bounded I/O budget, shared by connector frames and the resulting persisted state."""


async def wait_until[T](
    read: Callable[[], Awaitable[T | None]],
    description: str,
    *,
    within: float = CONDITION_TIMEOUT_SECONDS,
    changed: asyncio.Event | None = None,
) -> T:
    """Return the first non-None observation. Notifications wake frame waits; persisted
    state is polled when there is no notification port. Unrelated changes never reset
    the deadline, and an already satisfied condition returns immediately."""
    budget = asyncio.timeout(within)
    try:
        async with budget:
            while True:
                if changed is not None:
                    changed.clear()
                if (observed := await read()) is not None:
                    return observed
                if changed is None:
                    await asyncio.sleep(0.01)
                else:
                    await changed.wait()
    except TimeoutError as error:
        if not budget.expired():
            raise
        message = f"Timed out after {within:g} s waiting for {description}."
        raise TimeoutError(message) from error


async def wait_for_item[T](
    read: Callable[[], Awaitable[Iterable[T]]],
    matches: Callable[[T], bool],
    description: str,
    *,
    within: float = CONDITION_TIMEOUT_SECONDS,
) -> T:
    """The first item `read` returns that `matches`, polled as `wait_until` does."""

    async def matching_item() -> T | None:
        return next((item for item in await read() if matches(item)), None)

    return await wait_until(matching_item, description, within=within)


async def turn_in_state(world: World, turn: TurnId | str, state: TurnState) -> TurnRecord:
    """The turn's stored record once it is in `state`, polled as `wait_until` does."""
    turn_id = TurnId.parse(str(turn))

    async def observed() -> TurnRecord | None:
        record = await world.threads.storage.turns.find(turn_id)
        return record if record is not None and record.state is state else None

    return await wait_until(observed, f"turn {turn_id} to be {state.value}")
