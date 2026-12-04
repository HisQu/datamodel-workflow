"""Connector pairing and authentication (ADR-0009): the device authorization state
machine, exactly-once approval, and signed challenges that cannot be replayed or forged.
All devices and keys are fictional; the key pairs are made for each test."""

from __future__ import annotations

import asyncio
import base64
from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from dmw.accounts import (
    ConnectorDeviceState,
    DeviceDescription,
    DevicePollStatus,
    DevicePublicKey,
    PairingTicketState,
    SessionTransport,
    ToolApprovalMode,
)
from dmw.accounts.persistence.connectors import (
    CONNECTOR_DEVICES_COLLECTION_NAME,
    PAIRING_TICKETS_COLLECTION_NAME,
    ConnectorDeviceRepository,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.persistence.mongo import MongoDocumentCollection, open_mongo_database_connection
from tests.accounts.support import (
    SERVER_ORIGIN,
    invite_and_accept,
    log_in,
    principal_of,
    set_up_administrator,
)
from tests.support import at

if TYPE_CHECKING:
    from dmw.accounts import (
        AccountsModule,
        AuthenticatedSession,
        ConnectorDevice,
        StartedDeviceAuthorization,
        User,
    )
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.ids import ConnectorId
    from dmw.kernel.persistence.documents import Document, InsertOutcome
    from tests.accounts.support import ControlledClock
    from tests.support import JsonLogCapture

POLL_INTERVAL: Final = timedelta(seconds=5)

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


def _encoded(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _device(key: Ed25519PrivateKey) -> DeviceDescription:
    return DeviceDescription(
        public_key=DevicePublicKey.parse(_encoded(key.public_key().public_bytes_raw())),
        label="Fictional laptop",
        platform_os="win32",
        platform_arch="x64",
        connector_version="0.1.0",
    )


def _signature(key: Ed25519PrivateKey, connector_id: ConnectorId, nonce: str) -> str:
    message = f"dmw-connector-auth/1\n{SERVER_ORIGIN}\n{connector_id}\n{nonce}".encode()
    return _encoded(key.sign(message))


async def _signed_in(accounts: AccountsModule, user: User) -> AuthenticatedSession:
    """A browser session of the user's, as the page that makes a pairing ticket has."""
    token = await log_in(accounts, user)
    return await accounts.sessions.authenticate(token, SessionTransport.BEARER)


async def _paired(
    accounts: AccountsModule, owner: User, key: Ed25519PrivateKey
) -> tuple[StartedDeviceAuthorization, ConnectorId]:
    started = await accounts.connector_pairing.start(_device(key))
    connector = await accounts.connector_pairing.approve(principal_of(owner), started.user_code)
    return started, connector.id


async def test_pairing_goes_from_pending_to_approved_and_polling_too_fast_slows_down(
    connector_accounts: AccountsModule, clock: ControlledClock
) -> None:
    administrator = await set_up_administrator(connector_accounts)
    pairing = connector_accounts.connector_pairing
    started = await pairing.start(_device(Ed25519PrivateKey.generate()))

    first = await pairing.poll(started.device_code)
    too_fast = await pairing.poll(started.device_code)
    looked_up = await pairing.look_up(started.user_code)
    connector = await pairing.approve(principal_of(administrator), started.user_code)
    clock.advance(POLL_INTERVAL)
    approved = await pairing.poll(started.device_code)

    assert (first.status, too_fast.status) == (DevicePollStatus.PENDING, DevicePollStatus.SLOW_DOWN)
    assert looked_up.device.public_key.fingerprint == connector.device.public_key.fingerprint
    assert approved.status is DevicePollStatus.APPROVED
    assert approved.connector_id == connector.id
    assert connector.state is ConnectorDeviceState.ACTIVE
    assert [c.id for c in await pairing.list_connectors(principal_of(administrator))] == [
        connector.id
    ]


async def test_denied_and_expired_pairings_cannot_be_approved(
    connector_accounts: AccountsModule, clock: ControlledClock
) -> None:
    administrator = await set_up_administrator(connector_accounts)
    pairing = connector_accounts.connector_pairing
    denied = await pairing.start(_device(Ed25519PrivateKey.generate()))
    expiring = await pairing.start(_device(Ed25519PrivateKey.generate()))

    await pairing.deny(principal_of(administrator), denied.user_code)
    clock.advance(timedelta(minutes=11))

    assert (await pairing.poll(denied.device_code)).status is DevicePollStatus.DENIED
    assert (await pairing.poll(expiring.device_code)).status is DevicePollStatus.EXPIRED
    for user_code in (denied.user_code, expiring.user_code):
        with pytest.raises(DmwError) as refused:
            await pairing.approve(principal_of(administrator), user_code)
        assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION


async def test_approving_twice_at_once_pairs_exactly_one_account(
    connector_accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(connector_accounts)
    member = await invite_and_accept(connector_accounts, administrator, "mira.member")
    pairing = connector_accounts.connector_pairing
    started = await pairing.start(_device(Ed25519PrivateKey.generate()))

    outcomes = await asyncio.gather(
        pairing.approve(principal_of(administrator), started.user_code),
        pairing.approve(principal_of(member), started.user_code),
        return_exceptions=True,
    )

    failures = [outcome for outcome in outcomes if isinstance(outcome, DmwError)]
    assert len(failures) == 1
    assert failures[0].code is ErrorCode.ILLEGAL_STATE_TRANSITION
    paired = await pairing.list_connectors(principal_of(administrator)) + (
        await pairing.list_connectors(principal_of(member))
    )
    assert len(paired) == 1


async def test_a_pairing_ticket_names_its_account_then_pairs_that_pc_at_once(
    connector_accounts: AccountsModule,
) -> None:
    """F122: the ticket made in the signed-in page names its account to the PC before the
    person connects; the connector's authorization then starts approved, and only the
    browser's own account learns which PC it paired (W-06)."""
    administrator = await set_up_administrator(connector_accounts)
    member = await invite_and_accept(connector_accounts, administrator, "mira.member")
    pairing = connector_accounts.connector_pairing
    issued = await pairing.issue_ticket(await _signed_in(connector_accounts, member))

    holder = await pairing.look_up_ticket(issued.secret)
    started = await pairing.start(_device(Ed25519PrivateKey.generate()), issued.secret)
    polled = await pairing.poll(started.device_code)

    assert holder.user.id == member.id
    assert polled.status is DevicePollStatus.APPROVED
    assert [c.id for c in await pairing.list_connectors(principal_of(member))] == [
        polled.connector_id
    ]
    ticket = await pairing.own_ticket(principal_of(member), issued.ticket.id)
    assert (ticket.stored_state, ticket.connector_id) == (
        PairingTicketState.USED,
        polled.connector_id,
    )
    with pytest.raises(DmwError) as not_theirs:
        await pairing.own_ticket(principal_of(administrator), issued.ticket.id)
    assert not_theirs.value.code is ErrorCode.RESOURCE_NOT_FOUND


async def test_a_pairing_ticket_pairs_one_pc_only_while_it_is_the_newest_and_unexpired(
    connector_accounts: AccountsModule,
    clock: ControlledClock,
    monkeypatch: pytest.MonkeyPatch,
    json_logs: JsonLogCapture,
) -> None:
    """F122: a ticket is used at most once, even by two PCs at once; only the newest counts,
    also of two made at once; an expired one, or any other token, starts nothing."""
    administrator = await set_up_administrator(connector_accounts)
    pairing = connector_accounts.connector_pairing
    principal = principal_of(administrator)
    signed_in = await _signed_in(connector_accounts, administrator)
    inserting = MongoDocumentCollection.insert_one
    arrived: list[None] = []
    both_superseded = asyncio.Event()

    async def insert_once_both_superseded(
        collection: MongoDocumentCollection, document: Document
    ) -> InsertOutcome:
        # Two tabs at once: each ends the older tickets before either stores its own.
        if collection.name == PAIRING_TICKETS_COLLECTION_NAME and len(arrived) < 2:
            arrived.append(None)
            if len(arrived) == 2:
                both_superseded.set()
            await both_superseded.wait()
        return await inserting(collection, document)

    monkeypatch.setattr(MongoDocumentCollection, "insert_one", insert_once_both_superseded)
    made_together = await asyncio.gather(
        pairing.issue_ticket(signed_in), pairing.issue_ticket(signed_in)
    )
    still_counting = await asyncio.gather(
        *(pairing.look_up_ticket(ticket.secret) for ticket in made_together),
        return_exceptions=True,
    )
    newest = await pairing.issue_ticket(signed_in)
    refused: list[DmwError] = []
    for older in made_together:
        with pytest.raises(DmwError) as superseded:
            await pairing.start(_device(Ed25519PrivateKey.generate()), older.secret)
        refused.append(superseded.value)

    outcomes = await asyncio.gather(
        pairing.start(_device(Ed25519PrivateKey.generate()), newest.secret),
        pairing.start(_device(Ed25519PrivateKey.generate()), newest.secret),
        return_exceptions=True,
    )
    expiring = await pairing.issue_ticket(signed_in)
    clock.advance(timedelta(minutes=11))
    device_code = (await pairing.start(_device(Ed25519PrivateKey.generate()))).device_code
    for secret in (newest.secret, expiring.secret, device_code):
        with pytest.raises(DmwError) as refusal:
            await pairing.start(_device(Ed25519PrivateKey.generate()), secret)
        refused.append(refusal.value)

    assert [isinstance(found, DmwError) for found in still_counting].count(False) == 1
    assert [isinstance(outcome, DmwError) for outcome in outcomes].count(True) == 1
    assert len(await pairing.list_connectors(principal)) == 1
    assert {error.code for error in refused} == {ErrorCode.RESOURCE_NOT_FOUND}
    # The connector learns nothing more; the server's log says why (F122, 29 Oct regression).
    assert _refusal_reasons(json_logs) == {"superseded", "used", "expired", "not_a_ticket"}


def _refusal_reasons(json_logs: JsonLogCapture) -> set[str]:
    return {
        str(at(entry, "fields", "reason"))
        for entry in json_logs.entries()
        if entry["message"] == "A pairing ticket was refused"
    }


async def test_a_pairing_ticket_ends_for_good_with_the_session_that_made_it(
    connector_accounts: AccountsModule,
    monkeypatch: pytest.MonkeyPatch,
    json_logs: JsonLogCapture,
) -> None:
    """F122: a sign-out, reset or disable ends the session, and the ticket with it; enabling
    the account again doesn't bring it back. A session that ends while the PC pairs leaves
    no active connector behind (the fence `SessionService.start` uses)."""
    administrator = await set_up_administrator(connector_accounts)
    member = await invite_and_accept(connector_accounts, administrator, "mira.member")
    pairing = connector_accounts.connector_pairing
    sessions = connector_accounts.sessions
    disabled_meanwhile = await pairing.issue_ticket(await _signed_in(connector_accounts, member))
    await connector_accounts.users.disable(principal_of(administrator), member.id)
    await connector_accounts.users.enable(principal_of(administrator), member.id)
    with pytest.raises(DmwError) as after_disable:
        await pairing.look_up_ticket(disabled_meanwhile.secret)
    racing = await pairing.issue_ticket(await _signed_in(connector_accounts, member))
    inserting = ConnectorDeviceRepository.insert

    async def insert_while_the_sessions_end(
        repository: ConnectorDeviceRepository, connector: ConnectorDevice
    ) -> bool:
        inserted = await inserting(repository, connector)
        await sessions.revoke_all_of(connector.user_id)
        return inserted

    monkeypatch.setattr(ConnectorDeviceRepository, "insert", insert_while_the_sessions_end)
    with pytest.raises(DmwError) as while_pairing:
        await pairing.start(_device(Ed25519PrivateKey.generate()), racing.secret)

    assert {after_disable.value.code, while_pairing.value.code} == {ErrorCode.RESOURCE_NOT_FOUND}
    assert _refusal_reasons(json_logs) == {"session_ended"}
    assert [c.state for c in await pairing.list_connectors(principal_of(member))] == [
        ConnectorDeviceState.REVOKED
    ]


async def test_a_signed_challenge_authenticates_once_and_only_with_the_device_key(
    connector_accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(connector_accounts)
    key = Ed25519PrivateKey.generate()
    _, connector_id = await _paired(connector_accounts, administrator, key)
    authentication = connector_accounts.connector_authentication

    challenge = authentication.issue_challenge()
    authenticated = await authentication.authenticate(
        nonce=challenge.nonce,
        connector_id=connector_id,
        signature=_signature(key, connector_id, challenge.nonce),
    )
    assert authenticated.principal.user_id == administrator.id
    assert challenge.server_origin == SERVER_ORIGIN

    replayed = authentication.authenticate(
        nonce=challenge.nonce,
        connector_id=connector_id,
        signature=_signature(key, connector_id, challenge.nonce),
    )
    fresh = authentication.issue_challenge()
    forged = authentication.authenticate(
        nonce=fresh.nonce,
        connector_id=connector_id,
        signature=_signature(Ed25519PrivateKey.generate(), connector_id, fresh.nonce),
    )
    for attempt in (replayed, forged):
        with pytest.raises(DmwError) as refused:
            await attempt
        assert refused.value.code is ErrorCode.AUTHENTICATION_REQUIRED


async def test_late_or_revoked_connectors_are_refused(
    connector_accounts: AccountsModule, clock: ControlledClock
) -> None:
    administrator = await set_up_administrator(connector_accounts)
    key = Ed25519PrivateKey.generate()
    _, connector_id = await _paired(connector_accounts, administrator, key)
    authentication = connector_accounts.connector_authentication

    late = authentication.issue_challenge()
    clock.advance(timedelta(seconds=11))
    with pytest.raises(DmwError) as too_late:
        await authentication.authenticate(
            nonce=late.nonce,
            connector_id=connector_id,
            signature=_signature(key, connector_id, late.nonce),
        )
    await connector_accounts.connector_pairing.revoke(principal_of(administrator), connector_id)
    after_revocation = authentication.issue_challenge()
    with pytest.raises(DmwError) as revoked:
        await authentication.authenticate(
            nonce=after_revocation.nonce,
            connector_id=connector_id,
            signature=_signature(key, connector_id, after_revocation.nonce),
        )

    assert too_late.value.code is ErrorCode.AUTHENTICATION_REQUIRED
    assert revoked.value.code is ErrorCode.CONNECTOR_REVOKED
    assert await authentication.active_connector(connector_id) is None


async def test_only_its_owner_names_a_pc_and_clearing_goes_back_to_its_own_name(
    connector_accounts: AccountsModule,
) -> None:
    """F78, W-06: the name a person gives their PC is shown everywhere; the computer's own
    name stays in the record; nobody else renames it, and a revoked PC keeps its name."""
    administrator = await set_up_administrator(connector_accounts)
    member = await invite_and_accept(connector_accounts, administrator, "fictional.member")
    _, connector_id = await _paired(connector_accounts, member, Ed25519PrivateKey.generate())
    pairing = connector_accounts.connector_pairing

    renamed = await pairing.rename(principal_of(member), connector_id, "  Desk in the archive  ")
    assert (renamed.given_name, renamed.display_name, renamed.device.label) == (
        "Desk in the archive",
        "Desk in the archive",
        "Fictional laptop",
    )
    with pytest.raises(DmwError) as not_theirs:
        await pairing.rename(principal_of(administrator), connector_id, "Taken over")
    cleared = await pairing.rename(principal_of(member), connector_id, "")
    assert (cleared.given_name, cleared.display_name) == (None, "Fictional laptop")
    await pairing.revoke(principal_of(member), connector_id)
    with pytest.raises(DmwError) as revoked:
        await pairing.rename(principal_of(member), connector_id, "Too late")

    assert not_theirs.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert revoked.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION


async def test_a_pcs_tool_approval_is_automatic_until_its_owner_sets_it_in_the_app(
    connector_accounts: AccountsModule,
) -> None:
    """Johannes, 3 Nov 18:47: tool approval is a setting in the web app, per PC. A PC paired
    now is Automatic (built provisionally, awaiting acceptance); only its owner changes it, and
    the PC's connector reads it while the PC is active."""
    administrator = await set_up_administrator(connector_accounts)
    member = await invite_and_accept(connector_accounts, administrator, "fictional.member")
    _, connector_id = await _paired(connector_accounts, member, Ed25519PrivateKey.generate())
    pairing = connector_accounts.connector_pairing
    authentication = connector_accounts.connector_authentication

    paired = await pairing.owned(principal_of(member), connector_id)
    assert paired.tool_approval is ToolApprovalMode.AUTOMATIC
    asking = await pairing.set_tool_approval(
        principal_of(member), connector_id, ToolApprovalMode.ASK_IN_APP
    )
    assert asking.tool_approval is ToolApprovalMode.ASK_IN_APP
    active = await authentication.active_connector(connector_id)
    assert active is not None
    assert active.tool_approval is ToolApprovalMode.ASK_IN_APP
    assert (await pairing.rename(principal_of(member), connector_id, "Desk")).tool_approval is (
        ToolApprovalMode.ASK_IN_APP
    ), "a rename leaves the setting"
    with pytest.raises(DmwError) as not_theirs:
        await pairing.set_tool_approval(
            principal_of(administrator), connector_id, ToolApprovalMode.AUTOMATIC
        )
    await pairing.revoke(principal_of(member), connector_id)
    with pytest.raises(DmwError) as revoked:
        await pairing.set_tool_approval(
            principal_of(member), connector_id, ToolApprovalMode.AUTOMATIC
        )

    assert not_theirs.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert revoked.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION


async def test_a_pc_stored_before_tool_approval_was_a_setting_reads_automatic(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings
) -> None:
    """The orchestrator's go, 3 Nov 18:51: a PC's record without the field reads Automatic, so
    PCs paired before the setting need no migration (built provisionally, awaiting acceptance)."""
    administrator = await set_up_administrator(accounts)
    _, connector_id = await _paired(accounts, administrator, Ed25519PrivateKey.generate())
    await accounts.connector_pairing.set_tool_approval(
        principal_of(administrator), connector_id, ToolApprovalMode.ASK_IN_APP
    )
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        devices = connection.document_collection(CONNECTOR_DEVICES_COLLECTION_NAME)
        assert await devices.update_one(
            {"_id": connector_id.value}, {"$unset": {"tool_approval": ""}}
        )

    owned = await accounts.connector_pairing.owned(principal_of(administrator), connector_id)
    active = await accounts.connector_authentication.active_connector(connector_id)
    assert owned.tool_approval is ToolApprovalMode.AUTOMATIC
    assert active is not None
    assert active.tool_approval is ToolApprovalMode.AUTOMATIC
