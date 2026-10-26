"""Module A's project rule `publish_to_researchspace` for module D (knowledge-data.md K-13): the
port D reads it through, and D's reaction when A records a change. A alone records the rule;
D applies it, so neither imports the other (architecture §4.3)."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts import ProjectRuleName
from dmw.kernel.events import ProjectRulesChanged
from dmw.kernel.ids import ProjectId

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.data import KnowledgeData
    from dmw.kernel.events import EventBus


@final
class AccountsPublishingRules:
    """`PublishingRules` over module A's project rules in force."""

    __slots__ = ("_accounts",)

    def __init__(self, accounts: AccountsModule) -> None:
        self._accounts = accounts

    async def publishes(self, project_id: str) -> bool:
        rules = await self._accounts.project_settings.in_force(ProjectId.parse(project_id))
        return rules.publish_to_researchspace

    async def publishing_projects(self) -> frozenset[str]:
        everywhere = await self._accounts.project_settings.in_force_everywhere()
        return frozenset(
            str(project) for project, rules in everywhere.items() if rules.publish_to_researchspace
        )


def connect_publishing_rules(
    accounts: AccountsModule, knowledge: KnowledgeData, events: EventBus
) -> None:
    """Module D reads the rule through its port and re-applies ResearchSpace's configuration
    when module A records a change of it."""
    knowledge.researchspace.attach_rules(AccountsPublishingRules(accounts))

    async def apply(event: ProjectRulesChanged) -> None:
        if ProjectRuleName.PUBLISH_TO_RESEARCHSPACE.value in event.rules:
            await knowledge.researchspace.rule_changed(event.project_id)

    events.subscribe(ProjectRulesChanged, apply)
