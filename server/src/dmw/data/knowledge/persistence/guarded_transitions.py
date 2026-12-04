"""Moving a stored record along its state machine: the write names the state it moves from,
so of two writers only one moves it (exports, ResearchSpace publications)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from enum import StrEnum

    from pydantic import JsonValue

    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.state_machine import StateMachine


async def guarded_transition[StateT: StrEnum, EventT: StrEnum](  # noqa: PLR0913 - the write's parts, by keyword
    collection: DocumentCollection,
    machine: StateMachine[StateT, EventT],
    *,
    key: object,
    state: StateT,
    event: EventT,
    changed_state: StateT,
    payload_field: str,
    payload: dict[str, JsonValue],
) -> Document:
    """Write `payload` and the state `event` leads to, if the record is still in `state`.
    `changed_state` must be that state; anything else is a defect."""
    target = machine.apply(state, event)
    if changed_state is not target:
        raise DmwError(
            ErrorCode.INTERNAL_ERROR,
            "A change names another state than its event leads to.",
            details={"state_machine": machine.name, "event": event.value},
        )
    updated = await collection.find_one_and_update(
        {"_id": key, "state": state.value},
        {"$set": {"state": target.value, payload_field: payload}},
    )
    if updated is None:
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "The record moved on meanwhile; read it again.",
            details={"state_machine": machine.name, "state": state.value},
        )
    return updated
