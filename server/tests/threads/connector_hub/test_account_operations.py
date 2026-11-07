"""The account operations the hub follows (`agent_account/1`; connector-protocol.md, C1-P2
design note I2 to I5, attack list A2 to A10). Only the operation's own current connection, as its
user, changes it; an answer counts once; an end never changes; the PC keeps at most a bounded
number, and a silent one ends. Pure: no database, no socket. Fictional IDs only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, cast

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, UserId, generate_uuid7
from dmw.threads.connector_hub.account_operations import (
    FOLLOW,
    KEPT_AFTER_END,
    MAXIMUM_PER_CONNECTOR,
    REQUESTED,
    AccountOperations,
    AccountRequest,
)
from dmw.threads.connector_hub.connection import ConnectorConnection
from dmw.threads.connector_hub.pc_requests import PcRequestUnanswered
from dmw.threads.protocol.agent_account_messages import (
    AgentAccountAction,
    AgentAccountChanged,
    AgentAccountFailure,
    AgentAccountRefusal,
    AgentAccountStarted,
    AgentAccountState,
)
from dmw.threads.protocol.turns import AgentSetupKind

if TYPE_CHECKING:
    from dmw.threads.connector_hub.account_operations import AccountOperation
    from dmw.threads.connector_hub.transport import ConnectorSocket

START: datetime = datetime(2026, 11, 7, 8, 0, tzinfo=UTC)


class _Clock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now


class _Pcs:
    """The hub's current connection per connector, as the registry asks for it."""

    def __init__(self) -> None:
        self.current: dict[ConnectorId, ConnectorConnection] = {}

    def connect(self, connector_id: ConnectorId, user_id: UserId) -> ConnectorConnection:
        connection = ConnectorConnection(
            socket=cast("ConnectorSocket", object()),
            connection_id=str(generate_uuid7()),
            connector_id=connector_id,
            user_id=user_id,
            opened_at=START,
            last_received_at=START,
            features=frozenset(),
        )
        previous = self.current.get(connector_id)
        if previous is not None:
            previous.closed = True
        self.current[connector_id] = connection
        return connection

    def connection(self, connector_id: ConnectorId) -> ConnectorConnection | None:
        return self.current.get(connector_id)


def _request(
    key: str = "click-1", action: AgentAccountAction = AgentAccountAction.SIGN_OUT
) -> AccountRequest:
    return AccountRequest(
        client_request_id=key,
        agent_id="fictional-agent",
        setup=AgentSetupKind.DMW_ONLY,
        action=action,
    )


def _world() -> tuple[_Clock, _Pcs, AccountOperations]:
    clock, pcs = _Clock(), _Pcs()
    return clock, pcs, AccountOperations(now=clock, current_connection=pcs.connection)


def _opened(
    operations: AccountOperations, connection: ConnectorConnection, key: str = "click-1"
) -> AccountOperation:
    return operations.open(
        connection,
        connection.user_id,
        _request(key),
        operation_id=str(generate_uuid7()),
        start_message_id=str(generate_uuid7()),
    )


def _answer(
    operations: AccountOperations,
    connection: ConnectorConnection,
    operation: AccountOperation,
    outcome: AgentAccountState | AgentAccountRefusal = AgentAccountState.STARTING,
) -> None:
    operations.answered(
        connection,
        operation.start_message_id,
        AgentAccountStarted(operation_id=operation.operation_id, outcome=outcome),
    )


def _change(
    operations: AccountOperations,
    connection: ConnectorConnection,
    operation: AccountOperation,
    state: AgentAccountState,
    failure: AgentAccountFailure | None = None,
) -> None:
    operations.changed(
        connection,
        AgentAccountChanged(operation_id=operation.operation_id, state=state, failure=failure),
    )


def _state(
    operations: AccountOperations, pc: ConnectorConnection, operation: AccountOperation
) -> object:
    current = operations.current(pc.connector_id, operation.operation_id)
    assert current is not None
    return current.state


def test_reports_are_shown_as_the_connector_sends_them_and_an_end_never_changes() -> None:
    """P1 owns the transitions, `checking → awaiting_person` in a change of account included;
    the server shows each report and keeps only that an end is final (lead, 7 Nov 08:14)."""
    _, pcs, operations = _world()
    pc = pcs.connect(ConnectorId.generate(), UserId.generate())
    operation = _opened(operations, pc)
    assert operation.state == REQUESTED

    _answer(operations, pc, operation)
    _change(operations, pc, operation, AgentAccountState.CHECKING)
    _change(operations, pc, operation, AgentAccountState.AWAITING_PERSON)
    assert _state(operations, pc, operation) is AgentAccountState.AWAITING_PERSON

    _change(operations, pc, operation, AgentAccountState.FAILED, AgentAccountFailure.NOT_VERIFIED)
    _change(operations, pc, operation, AgentAccountState.SUCCEEDED)
    ended = operations.current(pc.connector_id, operation.operation_id)
    assert ended is not None
    assert (ended.state, ended.failure) == (
        AgentAccountState.FAILED,
        AgentAccountFailure.NOT_VERIFIED,
    )


def test_only_the_operations_own_current_connection_as_its_user_changes_it() -> None:
    """A2, A3: another PC's connector is refused. Once the PC's connection is replaced, the
    operation has ended `no_answer`, and neither the old connection nor its replacement
    changes it."""
    _, pcs, operations = _world()
    owner = UserId.generate()
    connector_id = ConnectorId.generate()
    first = pc = pcs.connect(connector_id, owner)
    operation = _opened(operations, first)
    _answer(operations, first, operation)

    other_pc = pcs.connect(ConnectorId.generate(), UserId.generate())
    _change(operations, other_pc, operation, AgentAccountState.SUCCEEDED)
    assert _state(operations, pc, operation) is AgentAccountState.STARTING

    replacement = pcs.connect(connector_id, owner)
    assert _state(operations, pc, operation) is PcRequestUnanswered.NO_ANSWER
    _change(operations, first, operation, AgentAccountState.SUCCEEDED)
    _change(operations, replacement, operation, AgentAccountState.SUCCEEDED)
    assert _state(operations, pc, operation) is PcRequestUnanswered.NO_ANSWER


def test_a_report_under_another_user_on_the_same_connection_id_is_refused() -> None:
    """I2: the connection's user must be the operation's user."""
    _, pcs, operations = _world()
    connector_id = ConnectorId.generate()
    pc = pcs.connect(connector_id, UserId.generate())
    operation = _opened(operations, pc)
    stranger = pcs.connect(connector_id, UserId.generate())
    stranger.connection_id = pc.connection_id

    _change(operations, stranger, operation, AgentAccountState.SUCCEEDED)

    assert _state(operations, pc, operation) == REQUESTED


def test_an_answer_counts_once_and_only_as_the_answer_to_its_start() -> None:
    """A6: an answer naming another start, a second answer, and one after the wait ended are
    dropped."""
    _, pcs, operations = _world()
    pc = pcs.connect(ConnectorId.generate(), UserId.generate())
    operation = _opened(operations, pc)

    operations.answered(
        pc,
        str(generate_uuid7()),
        AgentAccountStarted(operation_id=operation.operation_id, outcome=AgentAccountRefusal.BUSY),
    )
    assert _state(operations, pc, operation) == REQUESTED
    _answer(operations, pc, operation, AgentAccountState.AWAITING_PERSON)
    _answer(operations, pc, operation, AgentAccountState.STARTING)
    assert _state(operations, pc, operation) is AgentAccountState.AWAITING_PERSON

    late = _opened(operations, pc, key="click-2")
    operations.unanswered(pc.connector_id, late.operation_id)
    _answer(operations, pc, late)
    assert _state(operations, pc, late) is PcRequestUnanswered.NO_ANSWER


def test_a_retry_returns_the_same_operation_and_its_key_for_another_request_conflicts() -> None:
    """I4, A5: one key names one operation while it is remembered; no second one opens."""
    _, pcs, operations = _world()
    owner = UserId.generate()
    pc = pcs.connect(ConnectorId.generate(), owner)
    operation = _opened(operations, pc)

    assert operations.known(pc.connector_id, owner, _request()) == operation
    assert operations.known(pc.connector_id, UserId.generate(), _request()) is None
    with pytest.raises(DmwError) as conflict:
        operations.known(pc.connector_id, owner, _request(action=AgentAccountAction.SIGN_IN))
    assert conflict.value.code is ErrorCode.IDEMPOTENCY_KEY_CONFLICT


def test_at_the_bound_the_oldest_ended_one_goes_and_with_only_live_ones_the_answer_is_busy() -> (
    None
):
    """I5, A9: a PC keeps at most `MAXIMUM_PER_CONNECTOR`; with all of them live the server
    answers `busy` itself and keeps nothing, so nothing would be sent."""
    _, pcs, operations = _world()
    owner = UserId.generate()
    pc = pcs.connect(ConnectorId.generate(), owner)
    kept = [
        _opened(operations, pc, key=f"click-{number}") for number in range(MAXIMUM_PER_CONNECTOR)
    ]
    _answer(operations, pc, kept[2], AgentAccountRefusal.UNSUPPORTED)

    newer = _opened(operations, pc, key="click-new")
    listed = {
        operation.operation_id for operation in operations.of_connector(pc.connector_id, owner)
    }
    assert newer.state == REQUESTED
    assert kept[2].operation_id not in listed
    assert newer.operation_id in listed
    assert len(listed) == MAXIMUM_PER_CONNECTOR

    refused = _opened(operations, pc, key="click-refused")
    assert refused.state is AgentAccountRefusal.BUSY
    assert operations.known(pc.connector_id, owner, _request("click-refused")) is None
    assert len(operations.of_connector(pc.connector_id, owner)) == MAXIMUM_PER_CONNECTOR


def test_a_silent_operation_ends_no_answer_and_an_end_is_forgotten_later() -> None:
    """I5, A10: no end within `FOLLOW` of the request is `no_answer`; an ended operation and
    its key go `KEPT_AFTER_END` after its end."""
    clock, pcs, operations = _world()
    owner = UserId.generate()
    pc = pcs.connect(ConnectorId.generate(), owner)
    operation = _opened(operations, pc)
    _answer(operations, pc, operation, AgentAccountState.AWAITING_PERSON)

    clock.now = START + FOLLOW - timedelta(seconds=1)
    assert _state(operations, pc, operation) is AgentAccountState.AWAITING_PERSON
    clock.now = START + FOLLOW
    assert _state(operations, pc, operation) is PcRequestUnanswered.NO_ANSWER
    _change(operations, pc, operation, AgentAccountState.SUCCEEDED)
    assert _state(operations, pc, operation) is PcRequestUnanswered.NO_ANSWER

    clock.now = START + FOLLOW + KEPT_AFTER_END
    assert operations.of_connector(pc.connector_id, owner) == ()
    assert operations.known(pc.connector_id, owner, _request()) is None


@pytest.mark.asyncio
async def test_a_retry_while_the_pc_is_offline_is_the_same_operation_or_a_conflict() -> None:
    """I4, sol-loop S1: a key names its operation while it is remembered, also once the PC went
    offline. The retry gets that operation, ended `no_answer`, not `connector_offline`, and the
    same key for another request is still the conflict."""
    _, pcs, operations = _world()
    owner = UserId.generate()
    pc = pcs.connect(ConnectorId.generate(), owner)
    operation = _opened(operations, pc)
    del pcs.current[pc.connector_id]

    retried = await operations.request(pc.connector_id, owner, _request())
    assert (retried.operation_id, retried.state) == (
        operation.operation_id,
        PcRequestUnanswered.NO_ANSWER,
    )
    with pytest.raises(DmwError) as conflict:
        await operations.request(
            pc.connector_id, owner, _request(action=AgentAccountAction.SIGN_IN)
        )
    assert conflict.value.code is ErrorCode.IDEMPOTENCY_KEY_CONFLICT
    with pytest.raises(DmwError) as offline:
        await operations.request(pc.connector_id, owner, _request("click-new"))
    assert offline.value.code is ErrorCode.CONNECTOR_OFFLINE


def test_a_pcs_operations_are_listed_newest_first_and_only_to_their_user() -> None:
    _, pcs, operations = _world()
    owner = UserId.generate()
    pc = pcs.connect(ConnectorId.generate(), owner)
    older = _opened(operations, pc, key="click-1")
    newer = _opened(operations, pc, key="click-2")

    assert [kept.operation_id for kept in operations.of_connector(pc.connector_id, owner)] == [
        newer.operation_id,
        older.operation_id,
    ]
    assert operations.of_connector(pc.connector_id, UserId.generate()) == ()
