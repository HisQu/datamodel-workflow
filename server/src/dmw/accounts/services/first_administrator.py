"""First-run setup of the first administrator. There is no default account or password.

The operator sets `accounts.first_administrator_setup_token` and presents it once, with
the administrator's email, password and name. The insert carries a flag that a partial
unique index allows on one user only, so the setup succeeds exactly once per database,
even when two requests race. Afterwards the operator removes the token from the
configuration; until then it is useless anyway.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.credentials import SecretToken
from dmw.accounts.domain.users import AccountRole, AccountState, User
from dmw.accounts.persistence.ports.identity import AccountInsert
from dmw.accounts.services.shared_lookups import ResourceKindName, already_exists
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import UserId

if TYPE_CHECKING:
    from pydantic import SecretStr

    from dmw.accounts.domain.credentials import Password, PasswordPolicy
    from dmw.accounts.domain.values import DisplayName, EmailAddress
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.ports import Clock, PasswordHasher
    from dmw.accounts.services.permission_history import PermissionHistoryService


def _setup_closed(*, reason: str, message: str) -> DmwError:
    return DmwError(ErrorCode.FIRST_ADMINISTRATOR_SETUP_CLOSED, message, details={"reason": reason})


@final
class FirstAdministratorService:
    __slots__ = ("_clock", "_hasher", "_history", "_policy", "_setup_token", "_users")

    def __init__(  # noqa: PLR0913 - collaborators injected by keyword
        self,
        *,
        users: UserRecords,
        hasher: PasswordHasher,
        policy: PasswordPolicy,
        clock: Clock,
        configured_setup_token: SecretStr,
        history: PermissionHistoryService,
    ) -> None:
        self._history = history
        self._users = users
        self._hasher = hasher
        self._policy = policy
        self._clock = clock
        configured = configured_setup_token.get_secret_value()
        self._setup_token = SecretToken(configured) if configured else None

    async def is_open(self) -> bool:
        """Whether a setup token is configured and no first administrator exists yet."""
        return self._setup_token is not None and not await self._users.first_administrator_exists()

    async def set_up(
        self,
        setup_token: SecretToken,
        *,
        email: EmailAddress,
        password: Password,
        display_name: DisplayName,
    ) -> User:
        if self._setup_token is None:
            raise _setup_closed(
                reason="not_configured",
                message="First-administrator setup is off: no setup token is configured.",
            )
        if not setup_token.matches(self._setup_token):
            raise DmwError(ErrorCode.INVALID_CREDENTIALS, "The setup token is wrong.")
        if await self._users.first_administrator_exists():
            raise self._already_completed()
        self._policy.check(password)
        user = User(
            id=UserId.generate(),
            email=email,
            display_name=display_name,
            account_role=AccountRole.ADMINISTRATOR,
            state=AccountState.ACTIVE,
            created_at=self._clock.now(),
        )
        password_hash = await self._hasher.hash(password)
        outcome = await self._users.insert(user, password_hash, first_administrator=True)
        if outcome is AccountInsert.FIRST_ADMINISTRATOR_EXISTS:
            raise self._already_completed()
        if outcome is AccountInsert.EMAIL_TAKEN:
            raise already_exists(ResourceKindName.ACCOUNT, "An account with this email exists.")
        await self._history.account_changed(user, None, actor=user.id)
        return user

    @staticmethod
    def _already_completed() -> DmwError:
        return _setup_closed(
            reason="already_completed", message="The first administrator exists already."
        )
