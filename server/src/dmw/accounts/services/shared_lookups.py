"""Errors and lookups that several use cases share."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.accounts.domain.users import ACCOUNT_STATE_MACHINE
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.accounts.domain.projects import Project
    from dmw.accounts.domain.users import AccountEvent, User
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.persistence.ports.projects import ProjectRecords
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.state_machine import StateMachine


class ResourceKindName(StrEnum):
    """The `resource_kind` in not-found and already-exists errors."""

    ACCOUNT = "account"
    SESSION = "session"
    INVITATION = "invitation"
    JOIN_LINK = "join_link"
    PROJECT = "project"
    MEMBERSHIP = "membership"
    CURATOR_ASSIGNMENT = "curator_assignment"
    DEVICE_AUTHORIZATION = "device_authorization"
    PAIRING_TICKET = "pairing_ticket"
    CONNECTOR = "connector"
    COMPANION_APP = "companion_app"
    COMPANION_LINK = "companion_link"
    GROUP = "group"
    GROUP_MEMBER = "group_member"
    ACCESS_REQUEST = "access_request"


def not_found(kind: ResourceKindName, message: str) -> DmwError:
    return DmwError(ErrorCode.RESOURCE_NOT_FOUND, message, details={"resource_kind": kind.value})


def already_exists(kind: ResourceKindName, message: str) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_ALREADY_EXISTS, message, details={"resource_kind": kind.value}
    )


def lost_transition_error[StateT: StrEnum, EventT: StrEnum](
    machine: StateMachine[StateT, EventT], state_now: StateT, event: EventT
) -> DmwError:
    """For a conditional write that found its record in another state: someone else changed
    it first. Re-applying the event to the state found now raises the transition error
    that explains it. Returns an internal error only if that state allows the event."""
    machine.apply(state_now, event)
    return DmwError(
        ErrorCode.INTERNAL_ERROR,
        f"A conditional '{event}' write on a '{machine.name}' missed, although its state "
        f"'{state_now}' allows it.",
    )


async def existing_project(projects: ProjectRecords, project_id: ProjectId) -> Project:
    project = await projects.find_by_id(project_id)
    if project is None:
        raise not_found(ResourceKindName.PROJECT, "No project has this ID.")
    return project


async def existing_user(users: UserRecords, user_id: UserId) -> User:
    user = await users.find_by_id(user_id)
    if user is None:
        raise not_found(ResourceKindName.ACCOUNT, "No account has this ID.")
    return user


async def apply_account_event(users: UserRecords, user: User, event: AccountEvent) -> User:
    """Move `user` by `event` with one conditional write. If someone else changed the
    account first, raise the transition error its state now explains."""
    target = ACCOUNT_STATE_MACHINE.apply(user.state, event)
    changed = await users.change_state(user.id, expected=user.state, target=target)
    if changed is not None:
        return changed
    current = await existing_user(users, user.id)
    raise lost_transition_error(ACCOUNT_STATE_MACHINE, current.state, event)
