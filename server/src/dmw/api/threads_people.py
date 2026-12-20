"""Module A behind module C's `PeoplePermissions` and `RunPermissions` ports: who among a Run's
people may comment, propose, curate, see others' Runs or do what its Workflow needs, and what
would open what they lack (GS-8). Beside `threads_ports.py`, the other ports C's composition root
fills from A."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.accounts import Action, ProjectResource
from dmw.threads import RunPermission

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from pydantic import JsonValue

    from dmw.accounts import AccountsModule, Principal
    from dmw.api.composition.review_authority import ReviewAuthority
    from dmw.content.public.project import ItemLocation
    from dmw.kernel.action_decisions import AccessRemedy
    from dmw.kernel.ids import ProjectId, UserId

RUN_ERASURE_NEEDS: Final = (Action.MANAGE_MEMBERS, Action.DELETE_PROJECT)
"""Who may erase Runs with everything they wrote (F158 part 3): who manages the project's people
and may delete it. The erasure route requires each (`ThreadCaller.require_erasing_runs`); a Run's
viewer offers Remove by the same, in its overview and its live state."""


def run_action(permission: RunPermission) -> Action:
    """Module A's action for a permission a Run's Workflow needs (`RunPermission`)."""
    match permission:
        case RunPermission.MAKE_RELEASE:
            return Action.MAKE_RELEASE


def run_actions(needs: Collection[RunPermission]) -> tuple[Action, ...]:
    """Module A's actions for what a Run's Workflow needs, in one order for every caller."""
    return tuple(sorted({run_action(permission) for permission in needs}))


@final
class AccountsRunPermissions:
    """Module A's refusal of what a Run's Workflow needs (`RunPermission`) and of the right to
    open a fork, for one person while they are active; an inactive person is refused the first
    with no remedy."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def refusal(
        self, project_id: ProjectId, actor: UserId, needs: Collection[RunPermission]
    ) -> Mapping[str, JsonValue] | None:
        return await self._first_refused(project_id, actor, run_actions(needs))

    async def proposal_refusal(
        self, project_id: ProjectId, actor: UserId
    ) -> Mapping[str, JsonValue] | None:
        return await self._first_refused(project_id, actor, (Action.PROPOSE_CHANGE,))

    async def _first_refused(
        self, project_id: ProjectId, actor: UserId, actions: Sequence[Action]
    ) -> Mapping[str, JsonValue] | None:
        principal = await self._accounts.users.active_principal(actor)
        if principal is None:
            return None if not actions else {"action": actions[0].value, "remedy": None}
        for action in actions:
            details = await self._accounts.access.refusal_details(
                principal, action, ProjectResource(project_id)
            )
            if details is not None:
                return details
        return None


@final
class AccountsPeoplePermissions:
    """Module A's facts about people in a project's Runs, as the routes ask them: comment and
    proposal rights, and curating a change set review's items (ADR-0026-D7)."""

    __slots__ = ("_accounts", "_authority")

    def __init__(self, accounts: AccountsModule, authority: ReviewAuthority) -> None:
        self._accounts = accounts
        self._authority = authority

    async def may_comment(
        self, project_id: ProjectId, people: Collection[UserId]
    ) -> frozenset[UserId]:
        return await self._permitted(Action.COMMENT, project_id, people)

    async def may_propose(
        self, project_id: ProjectId, people: Collection[UserId]
    ) -> frozenset[UserId]:
        return await self._permitted(Action.PROPOSE_CHANGE, project_id, people)

    async def may_remove(
        self, project_id: ProjectId, people: Collection[UserId]
    ) -> frozenset[UserId]:
        allowed = frozenset(people)
        for action in RUN_ERASURE_NEEDS:
            allowed &= await self._permitted(action, project_id, allowed)
        return allowed

    async def see_others_runs(
        self, project_id: ProjectId, people: Collection[UserId]
    ) -> frozenset[UserId]:
        return await self._permitted(Action.READ_OTHERS_RUNS, project_id, people)

    async def lacking_run(
        self, project_id: ProjectId, people: Collection[UserId], needs: Collection[RunPermission]
    ) -> Mapping[UserId, AccessRemedy | None]:
        refused: dict[Principal, list[Action]] = {}
        lacking: dict[UserId, AccessRemedy | None] = {}
        for user_id in people:
            principal = await self._accounts.users.active_principal(user_id)
            for action in run_actions(needs):
                if principal is None or not await self._accounts.access.can(
                    principal, action, ProjectResource(project_id)
                ):
                    lacking[user_id] = None
                    if principal is not None:
                        refused[principal] = [action]
                    break
        if refused:
            remedies = await self._accounts.access.people_remedies(project_id, refused)
            lacking |= {
                user_id: next(iter(found.values()), None) for user_id, found in remedies.items()
            }
        return lacking

    async def missing_remedies(
        self,
        project_id: ProjectId,
        *,
        lacking_comment: Collection[UserId],
        lacking_propose: Collection[UserId],
    ) -> tuple[Mapping[UserId, AccessRemedy], Mapping[UserId, AccessRemedy]]:
        refused: dict[Principal, list[Action]] = {}
        for user_id in {*lacking_comment, *lacking_propose}:
            principal = await self._accounts.users.active_principal(user_id)
            if principal is not None:
                refused[principal] = [
                    action
                    for action, lacking in (
                        (Action.COMMENT, lacking_comment),
                        (Action.PROPOSE_CHANGE, lacking_propose),
                    )
                    if user_id in lacking
                ]
        remedies = await self._accounts.access.people_remedies(project_id, refused)
        return (
            {
                user_id: found[Action.COMMENT]
                for user_id, found in remedies.items()
                if Action.COMMENT in found
            },
            {
                user_id: found[Action.PROPOSE_CHANGE]
                for user_id, found in remedies.items()
                if Action.PROPOSE_CHANGE in found
            },
        )

    async def _permitted(
        self, action: Action, project_id: ProjectId, people: Collection[UserId]
    ) -> frozenset[UserId]:
        found: set[UserId] = set()
        for user_id in people:
            principal = await self._accounts.users.active_principal(user_id)
            if principal is not None and await self._accounts.access.can(
                principal, action, ProjectResource(project_id)
            ):
                found.add(user_id)
        return frozenset(found)

    async def curating(
        self, project_id: ProjectId, people: Collection[UserId], items: Sequence[ItemLocation]
    ) -> frozenset[UserId]:
        """The active ones among `people` who curate one of `items`, by the review routes'
        own answer (`ReviewAuthority.coverage_of`)."""
        found: set[UserId] = set()
        for user_id in people:
            principal = await self._accounts.users.active_principal(user_id)
            if principal is not None and await self._authority.coverage_of(
                principal, project_id, items
            ):
                found.add(user_id)
        return frozenset(found)
