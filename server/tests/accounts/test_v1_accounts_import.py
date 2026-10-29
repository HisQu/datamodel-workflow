"""DMW v1's user accounts come in once, keep their passwords, and nothing is imported twice
(`V1AccountsImport`, `dmw-import-v1-accounts`). Fictional accounts only; the v1 hashes are
made as v1 made them, with argon2-cffi's defaults."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
from argon2 import PasswordHasher as V1Hasher
from pymongo import AsyncMongoClient

from dmw.accounts import AccountRole, AccountState, PasswordCredentials, SessionTransport
from dmw.accounts.adapters.argon2_password_hasher import Argon2PasswordHasher
from dmw.accounts.domain.credentials import Password, PasswordHash
from dmw.accounts.persistence.users import USERS_COLLECTION_NAME
from dmw.accounts.services.permission_history import PermissionHistoryService
from dmw.accounts.services.v1_accounts_import import Refusal
from dmw.import_v1_accounts import describe, read_v1_users
from tests.accounts.support import CLIENT_ADDRESS, email

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule, User
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.ids import UserId

V1_PASSWORD = "fictional v1 password"  # noqa: S105 - fictional
CREATED = datetime(2026, 3, 1, 10, 0)  # noqa: DTZ001 - v1 stored naive UTC


def _v1_user(local_part: str, **fields: object) -> dict[str, object]:
    return {
        "username": local_part.title(),
        "email": f"{local_part.title()}@example.org",
        "password_hash": V1Hasher().hash(V1_PASSWORD),
        "email_verified": True,
        "created_at": CREATED,
        **fields,
    }


async def _stored_hash(settings: DmwSettings, address: str) -> str:
    client: AsyncMongoClient[dict[str, object]] = AsyncMongoClient(
        settings.mongo.connection_url.get_secret_value()
    )
    try:
        users = client[settings.mongo.database_name][USERS_COLLECTION_NAME]
        document = await users.find_one({"email": address})
    finally:
        await client.close()
    assert document is not None
    stored = document["password_hash"]
    assert isinstance(stored, str)
    return stored


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_v1_account_signs_in_with_its_v1_password_and_gets_this_installations_hash(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings
) -> None:
    v1_user = _v1_user("ada.curator", email_verified=False)

    counts = await accounts.v1_accounts.run([v1_user])

    assert (counts.read, counts.imported, counts.already_here, counts.refused) == (1, 1, 0, {})
    started = await accounts.sessions.log_in_with_password(
        PasswordCredentials(email=email("ada.curator"), password=Password(V1_PASSWORD)),
        SessionTransport.BEARER,
        client_address=CLIENT_ADDRESS,
    )
    user = started.user
    assert (user.account_role, user.state) == (AccountRole.MEMBER, AccountState.ACTIVE)
    assert user.display_name.text == "Ada.Curator"
    assert user.email_verified is False
    assert user.created_at == CREATED.replace(tzinfo=UTC)
    rehashed = await _stored_hash(mongo_accounts_settings, "ada.curator@example.org")
    assert rehashed != v1_user["password_hash"]
    hasher = Argon2PasswordHasher(mongo_accounts_settings.accounts.password_hashing)
    assert not hasher.needs_rehash(PasswordHash(rehashed))


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_second_run_imports_nothing_twice(accounts: AccountsModule) -> None:
    v1_users = [_v1_user("ada.curator"), _v1_user("bob.historian")]

    first = await accounts.v1_accounts.run(v1_users)
    second = await accounts.v1_accounts.run(v1_users)

    assert (first.imported, first.already_here) == (2, 0)
    assert (second.imported, second.already_here) == (0, 2)


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_an_account_whose_history_fails_is_taken_back_so_a_rerun_completes_it(
    accounts: AccountsModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    v1_users = [_v1_user("ada.curator"), _v1_user("bob.historian")]
    record = PermissionHistoryService.account_changed
    calls = 0

    async def failing_second(
        history: PermissionHistoryService,
        user: User,
        previous: AccountState | None,
        *,
        actor: UserId,
    ) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise ConnectionError
        await record(history, user, previous, actor=actor)

    # The service has __slots__, so its method is replaced on the class.
    monkeypatch.setattr(PermissionHistoryService, "account_changed", failing_second)
    with pytest.raises(ConnectionError):
        await accounts.v1_accounts.run(v1_users)
    monkeypatch.undo()

    rerun = await accounts.v1_accounts.run(v1_users)

    assert (rerun.imported, rerun.already_here) == (1, 1)


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_an_account_without_an_email_or_an_argon2_hash_is_refused_and_counted(
    accounts: AccountsModule,
) -> None:
    counts = await accounts.v1_accounts.run(
        [
            _v1_user("no.email", email="not an address"),
            _v1_user("bcrypt.user", password_hash="$2b$12$" + "x" * 53),
            _v1_user("broken.argon", password_hash="$argon2id$v=19$broken"),  # noqa: S106
            _v1_user("kept.user", username="   "),
        ]
    )

    assert counts.imported == 1
    assert counts.refused == {Refusal.NO_EMAIL: 1, Refusal.NO_PASSWORD_HASH: 2}
    kept = await accounts.sessions.log_in_with_password(
        PasswordCredentials(email=email("kept.user"), password=Password(V1_PASSWORD)),
        SessionTransport.BEARER,
        client_address=CLIENT_ADDRESS,
    )
    assert kept.user.display_name.text == "kept.user", "no v1 name: the email's local part"


def test_the_command_reads_the_lines_s2_writes_and_stops_on_a_bad_one() -> None:
    line = (
        '{"_id":{"$oid":"6ae293b5e521924f669960a9"},"username":"Ada",'
        '"email":"Ada.Curator@example.invalid","password_hash":"$argon2id$v=19$m=65536,t=3,p=4$x$y",'
        '"email_verified":true,"created_at":{"$date":{"$numberLong":"1772359200000"}}}'
    )

    users = read_v1_users([line, ""])

    assert isinstance(users, list)
    assert users[0]["email"] == "Ada.Curator@example.invalid"
    assert users[0]["created_at"] == datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
    assert read_v1_users([line, "not json"]) == (
        "Line 2 is not a JSON document; nothing was imported."
    )


def test_the_command_prints_counts_only() -> None:
    from dmw.accounts import V1ImportCounts  # noqa: PLC0415 - the type under test

    counts = V1ImportCounts(read=3, imported=1, already_here=1, refused={Refusal.NO_EMAIL: 1})

    assert describe(counts) == [
        "read: 3",
        "imported: 1",
        "already here (same email, left as it is): 1",
        "refused, no valid email: 1",
    ]
