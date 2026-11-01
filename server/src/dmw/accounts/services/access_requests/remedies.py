"""`AccessRemedies`: a refusal's remedy, named for whoever is refused (GS-8), as the kernel's
`AccessRemedy` every module serves. Asked only for a refusal over a missing grant."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.access_remedies import Decider, remedy
from dmw.accounts.domain.users import AccountRole
from dmw.kernel.action_decisions import AccessRemedy

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.accounts.domain.assessment import ProjectFacts
    from dmw.accounts.domain.permission_sets import Grant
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
        self,
        requester: UserId,
        grants: Iterable[Grant],
        *,
        project: ProjectFacts | None,
        reads_project: bool,
    ) -> dict[Grant, AccessRemedy]:
        """Each grant's remedy over one read. `reads_project`: the requester may read the
        project, so its groups and people are named to them (R3-5)."""
        wanted = frozenset(grants)
        if not wanted:
            return {}
        state = await self._reader.whole()
        accounts = await self._users.list_joinable()
        deciders = [
            Decider(user_id=user.id, administrator=user.account_role is AccountRole.ADMINISTRATOR)
            for user in accounts
        ]
        names = {user.id: user.display_name.text for user in accounts}
        requests_on = (await self._installed.current()).access_requests
        remedies: dict[Grant, AccessRemedy] = {}
        for grant in wanted:
            found = remedy(
                state,
                grant,
                project=project,
                requester=requester,
                deciders=deciders,
                named=reads_project,
                requests_on=requests_on,
            )
            remedies[grant] = AccessRemedy(
                needs=str(grant),
                holders=[state.groups[group_id].name.text for group_id in found.holders],
                deciders=[names[user_id] for user_id in found.deciders],
                can_request=found.can_request,
            )
        return remedies
