"""Bring the user accounts of DMW v1 (datamodel-workflow) into this installation, once.

v1 (`legacy/dmw/datamodel-workflow`, `src/datamodel_workflow/auth.py`) keeps one document
per user: `username`, `email`, `password_hash`, `email_verified`, `created_at`. It has no
roles, no administrators and no projects, and anyone could sign in with an unverified email.
So each v1 user becomes an active member here, without project memberships; an administrator
adds them to projects.

The password stays the person's own: v1 hashed with argon2-cffi's defaults (Argon2id), and
this installation verifies any Argon2 hash by the parameters it carries, then rehashes it with
its own at the first sign-in (`SessionService`). A hash that is not Argon2 is refused.

The email is the key: an address this installation holds already is left as it is, so a
second run imports nothing twice. Nothing is printed or returned but counts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import TYPE_CHECKING, final

from dmw.accounts.domain.credentials import PasswordHash
from dmw.accounts.domain.users import AccountRole, AccountState, User
from dmw.accounts.domain.values import DisplayName, EmailAddress
from dmw.accounts.persistence.ports.identity import AccountInsert
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import UserId

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.ports import PasswordHasher
    from dmw.accounts.services.permission_history import PermissionHistoryService


class Refusal(StrEnum):
    """Why a v1 account was not imported."""

    NO_EMAIL = "no valid email"
    NO_PASSWORD_HASH = "no Argon2 password hash"  # noqa: S105 - a reason, not a password


@dataclass(slots=True)
class V1ImportCounts:
    read: int = 0
    imported: int = 0
    already_here: int = 0
    """Accounts whose email this installation held already: left as they are."""
    refused: dict[Refusal, int] = field(default_factory=dict)


@final
class V1AccountsImport:
    __slots__ = ("_hasher", "_history", "_users")

    def __init__(
        self, *, users: UserRecords, hasher: PasswordHasher, history: PermissionHistoryService
    ) -> None:
        self._users = users
        self._hasher = hasher
        self._history = history

    async def run(self, v1_users: Iterable[Mapping[str, object]]) -> V1ImportCounts:
        """Import each v1 user document; the counts of what happened."""
        counts = V1ImportCounts()
        installation = await self._users.find_installation()
        for v1_user in v1_users:
            counts.read += 1
            account = self._account_of(v1_user)
            if isinstance(account, Refusal):
                counts.refused[account] = counts.refused.get(account, 0) + 1
                continue
            user, password_hash = account
            outcome = await self._users.insert(user, password_hash, first_administrator=False)
            if outcome is AccountInsert.EMAIL_TAKEN:
                counts.already_here += 1
                continue
            actor = installation.id if installation is not None else user.id
            try:
                await self._history.account_changed(user, None, actor=actor)
            except BaseException:
                # The account and its history go in together: without its event, the account
                # this run made goes again, so a rerun imports it whole.
                await self._users.delete(user.id)
                raise
            counts.imported += 1
        return counts

    def _account_of(self, v1_user: Mapping[str, object]) -> tuple[User, PasswordHash] | Refusal:
        try:
            email = EmailAddress.parse(_text(v1_user.get("email")))
        except DmwError:
            return Refusal.NO_EMAIL
        password_hash = PasswordHash(_text(v1_user.get("password_hash")))
        if not password_hash.encoded.startswith("$argon2") or not self._is_readable(password_hash):
            return Refusal.NO_PASSWORD_HASH
        created_at = v1_user.get("created_at")
        user = User(
            id=UserId.generate(),
            email=email,
            display_name=_display_name(v1_user.get("username"), email),
            account_role=AccountRole.MEMBER,
            state=AccountState.ACTIVE,
            created_at=_aware(created_at)
            if isinstance(created_at, datetime)
            else datetime.now(UTC),
            email_verified=v1_user.get("email_verified") is True,
        )
        return user, password_hash

    def _is_readable(self, password_hash: PasswordHash) -> bool:
        """Whether the hasher can decode the hash, so a sign-in can verify it."""
        try:
            self._hasher.needs_rehash(password_hash)
        except DmwError:
            return False
        return True


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _display_name(username: object, email: EmailAddress) -> DisplayName:
    """v1's username, or the email's local part where v1's name is no valid display name."""
    try:
        return DisplayName.parse(_text(username))
    except DmwError:
        return DisplayName.parse(email.normalised.split("@", 1)[0])


def _aware(moment: datetime) -> datetime:
    """v1 stored naive UTC (`datetime.utcnow()`)."""
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)
