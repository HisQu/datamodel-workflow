"""Module A's project rule `large_batch_pilot_above` for module C's batch step (R10): A alone
records it, C applies it, so neither imports the other (architecture §4.3)."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.kernel.ids import ProjectId


@final
class AccountsLargeBatchRule:
    """`LargeBatchRule` over module A's project rules in force."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def pilot_above(self, project_id: ProjectId) -> int | None:
        rules = await self._accounts.project_settings.in_force(project_id)
        return rules.large_batch_pilot_above
