"""`AccessRemedies`: a refusal's remedy, named for whoever is refused (GS-8), as the kernel's
`AccessRemedy` every module serves. Asked only for refusals over a missing grant."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.access_remedies import Person, reads_project, remedy
from dmw.accounts.domain.users import AccountRole
from dmw.accounts.services.permission_groups.guard import system_of
from dmw.kernel.action_decisions import AccessRemedy, RemedyGroup

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.accounts.domain.access_remedies import Remedy
    from dmw.accounts.domain.assessment import ProjectFacts
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_sets import Grant
    from dmw.accounts.domain.permission_state import PermissionState
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.kernel.ids import UserId


@final
class AccessRemedies:
    __slots__ = ("_installed", "_reader", "_users")

    def __init__(
        self, reader: PermissionReader, *, users: UserRecords, installed: InstalledSettings
    ) -> None:
        self._reader = reader
        self._users = users
        self._installed = installed

    async def named(
        self, people: Iterable[Person], grants: Iterable[Grant], *, project: ProjectFacts | None
    ) -> dict[UserId, dict[Grant, AccessRemedy]]:
        """Each person's remedy for each grant, over one read. Groups and people are named
        only to someone who may read the project (R3-5)."""
        wanted = frozenset(grants)
        refused = list(people)
        if not wanted or not refused:
            return {}
        state = await self._reader.whole()
        accounts = await self._users.list_joinable()
        deciders = [
            Person(user_id=user.id, administrator=user.account_role is AccountRole.ADMINISTRATOR)
            for user in accounts
        ]
        names = {user.id: user.display_name.text for user in accounts}
        requests_on = (await self._installed.current()).access_requests
        remedies: dict[UserId, dict[Grant, AccessRemedy]] = {}
        for person in refused:
            reads = project is not None and reads_project(state, person, project)
            remedies[person.user_id] = {
                grant: _named(
                    remedy(
                        state,
                        grant,
                        project=project,
                        requester=person.user_id,
                        deciders=deciders,
                        named=reads,
                        requests_on=requests_on,
                    ),
                    state,
                    names,
                )
                for grant in wanted
            }
        return remedies


def _named(found: Remedy, state: PermissionState, names: dict[UserId, str]) -> AccessRemedy:
    holders = [_holder(state, group_id) for group_id in found.holders]
    return AccessRemedy(
        needs=str(found.grant),
        holders=[holder.name for holder in holders],
        holder_groups=holders,
        deciders=[names[user_id] for user_id in found.deciders],
        can_request=found.can_request,
    )


def _holder(state: PermissionState, group_id: GroupId) -> RemedyGroup:
    """A group by its stored name, and which of DMW's own groups it is: a screen names those in
    its reader's language (PV3-8, walk 4 of 17 Nov)."""
    system = system_of(state, group_id)
    return RemedyGroup(
        name=state.groups[group_id].name.text, system=None if system is None else system.value
    )
