"""Users: who someone is, their account role and whether their account is active."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.credentials import PasswordHash
    from dmw.accounts.domain.values import DisplayName, EmailAddress
    from dmw.kernel.ids import UserId


class AccountRole(StrEnum):
    """`administrator`: manages accounts and creates projects. `member`: everyone else."""

    ADMINISTRATOR = "administrator"
    MEMBER = "member"


class AccountState(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"


class AccountEvent(StrEnum):
    DISABLE = "disable"
    ENABLE = "enable"


ACCOUNT_STATE_MACHINE: Final = StateMachine[AccountState, AccountEvent](
    name="account",
    transitions=[
        Transition(AccountState.ACTIVE, AccountEvent.DISABLE, AccountState.DISABLED),
        Transition(AccountState.DISABLED, AccountEvent.ENABLE, AccountState.ACTIVE),
    ],
)


@dataclass(frozen=True, slots=True, kw_only=True)
class User:
    """A user as others may see them. The password hash is not part of it."""

    id: UserId
    email: EmailAddress
    display_name: DisplayName
    account_role: AccountRole
    state: AccountState
    created_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class UserCredentials:
    """A user with their password hash. Only authentication sees this."""

    user: User
    password_hash: PasswordHash
