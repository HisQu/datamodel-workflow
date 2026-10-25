"""Adapters from module A to the ports project content (module B) declares, so B imports
nothing of A (architecture §4.3)."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.public.project import ProjectItemKind

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.accounts import AccountsModule
    from dmw.kernel.ids import ProjectId, UserId


@final
class AccountsProjectCurators:
    """`ProjectCurators` over accounts' curator assignments: kind-wide scopes only."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def curators_by_kind(
        self, project_id: ProjectId
    ) -> Mapping[ProjectItemKind, frozenset[UserId]]:
        known = {kind.value: kind for kind in ProjectItemKind}
        return {
            known[name]: users
            for name, users in (await self._accounts.curators.kind_curators(project_id)).items()
            if name in known
        }
