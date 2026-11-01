"""Account suggestions for putting people into a project's groups (F15): who may manage the
project's people finds an account by a few letters of its name or its whole email; the
installation's other accounts stay hidden from everyone else. People join a project through its
groups (permissions revision 3, `GroupMemberService`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.member_suggestions import (
    MAXIMUM_SUGGESTIONS,
    AccountSuggestion,
    SuggestionQuery,
    email_hint,
)
from dmw.accounts.domain.permissions import Action, ProjectResource
from dmw.accounts.services.shared_lookups import existing_project

if TYPE_CHECKING:
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.request_throttle import ClientAddress, RequestThrottle
    from dmw.kernel.ids import ProjectId


@final
class MemberService:
    __slots__ = ("_access", "_storage", "_suggestion_throttle")

    def __init__(
        self,
        *,
        storage: AccountRecords,
        access: AccessControl,
        suggestion_throttle: RequestThrottle,
    ) -> None:
        self._storage = storage
        self._access = access
        self._suggestion_throttle = suggestion_throttle

    async def suggest(
        self, principal: Principal, project_id: ProjectId, typed: str, address: ClientAddress
    ) -> list[AccountSuggestion]:
        """Accounts that match what was typed, for putting into a group (F15).
        Nothing for a query shorter than a few characters; `RATE_LIMITED` past the limit."""
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        query = SuggestionQuery.parse(typed)
        if query is None:
            return []
        self._suggestion_throttle.admit(principal.user_id, address)
        users = await self._storage.users.find_suggestions(
            query, excluding=(), limit=MAXIMUM_SUGGESTIONS
        )
        return [
            AccountSuggestion(
                user_id=user.id, display_name=user.display_name, email_hint=email_hint(user.email)
            )
            for user in users
        ]
