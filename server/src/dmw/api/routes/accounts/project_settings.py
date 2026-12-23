"""A project's rules and the installation's settings (accounts.md ST-1): read them
with who changed them last, and replace them with a reason. As GitHub and GitLab do it,
the installation sets defaults and limits, and each project chooses within them.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from collections.abc import Mapping
from datetime import datetime
from typing import Annotated, Final, Self

from fastapi import APIRouter, Query
from pydantic import Field, PositiveInt, field_validator, model_validator

from dmw.accounts import (
    DELETED_PROJECT_RESTORE_DAYS_RANGE,
    LARGE_BATCH_PILOT_ABOVE_WHEN_ON,
    REASON_MAXIMUM_LENGTH,
    AccountsModule,
    GroupId,
    InstallationCapacity,
    InstallationSettingName,
    InstallationSettings,
    InstallationSettingsRecord,
    MergeRule,
    ProjectRole,
    ProjectRuleName,
    ProjectRules,
    ProjectSettings,
    RegistrationClosure,
    RuleChange,
)
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.access.bodies import PersonBody, display_names, person_body
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.accounts.preferences import ReasoningLevelBody
from dmw.api.routes.accounts.requests import RequestBody
from dmw.api.routes.accounts.responses import ResponseBody
from dmw.kernel.config import ChangeKind, SelfMerge
from dmw.kernel.ids import ProjectId, UserId

settings_router = APIRouter(tags=["projects"])

DEFAULT_HISTORY_LIMIT: Final = 50
MAXIMUM_HISTORY_LIMIT: Final = 500

_INVALID_CHANGE: Final = problem_response_documentation(
    "`invalid_value`: the values already in force, or no reason."
)
_PROJECT_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    404: problem_response_documentation("`resource_not_found`: no such project."),
}


class MergeRuleBody(RequestBody):
    contributor: SelfMerge
    project_administrator: SelfMerge


class ProjectRulesBody(RequestBody):
    """A project's rules, or the rules a new project starts with."""

    merge_rules: dict[ChangeKind, MergeRuleBody] = Field(
        description="One rule per kind of change (ADR-0028)."
    )
    personal_skills_in_shared_threads: bool
    publish_to_researchspace: bool
    pinning_projects: list[str] | None = Field(
        description="If the project is a library, the IDs of the projects that may pin it "
        "(JD-2); None: every project, by whoever can read the library."
    )
    installation_merges_system_changes: bool = Field(
        description="The installation merges its own system change here, such as a move to a "
        "new DMW process ontology release; off, the change waits for the project's curators "
        "(MA-C1)."
    )
    new_member_group: str | None = Field(
        default=None,
        description="The ID of the project's own group a new join link and Add people start "
        "at; None: the project's Readers. Always None in the rules new projects start with.",
    )
    large_batch_pilot_above: PositiveInt | None = Field(
        default=None,
        description="Above this many plannable documents, a batch plan runs only at a released "
        "content version and after a pilot: a smaller completed batch of the same unit "
        "Workflow version with a result a curator accepted (R10). None, the default: off.",
    )

    @model_validator(mode="after")
    def _every_kind_has_a_rule(self) -> Self:
        if set(self.merge_rules) != set(ChangeKind):
            message = "merge_rules needs exactly one entry per kind of change"
            raise ValueError(message)
        return self

    @classmethod
    def of(cls, settings: ProjectSettings) -> Self:
        return cls(
            merge_rules={
                kind: MergeRuleBody(
                    contributor=rule.contributor, project_administrator=rule.project_administrator
                )
                for kind, rule in settings.merge_rules.items()
            },
            personal_skills_in_shared_threads=settings.personal_skills_in_shared_threads,
            publish_to_researchspace=settings.publish_to_researchspace,
            pinning_projects=None
            if settings.pinning_projects is None
            else sorted(str(project) for project in settings.pinning_projects),
            installation_merges_system_changes=settings.installation_merges_system_changes,
            new_member_group=None
            if settings.new_member_group is None
            else str(settings.new_member_group),
            large_batch_pilot_above=settings.large_batch_pilot_above,
        )

    def domain(self) -> ProjectSettings:
        """The rules as chosen; the retired ones are carried over by the service."""
        return ProjectSettings(
            new_member_role=ProjectRole.CONTRIBUTOR,
            merge_rules={
                kind: MergeRule(
                    contributor=rule.contributor, project_administrator=rule.project_administrator
                )
                for kind, rule in self.merge_rules.items()
            },
            personal_skills_in_shared_threads=self.personal_skills_in_shared_threads,
            publish_to_researchspace=self.publish_to_researchspace,
            pinning_projects=None
            if self.pinning_projects is None
            else frozenset(ProjectId.parse(project) for project in self.pinning_projects),
            release_roles=frozenset(),
            server_key_groups=frozenset(),
            installation_merges_system_changes=self.installation_merges_system_changes,
            new_member_group=None
            if self.new_member_group is None
            else GroupId.parse(self.new_member_group),
            large_batch_pilot_above=self.large_batch_pilot_above,
        )


class InstallationSettingsValuesBody(RequestBody):
    member_project_limit: PositiveInt | None = Field(description="None: no limit.")
    creator_curates: bool
    new_projects: ProjectRulesBody
    deleted_project_restore_days: int = Field(
        ge=DELETED_PROJECT_RESTORE_DAYS_RANGE.start,
        le=DELETED_PROJECT_RESTORE_DAYS_RANGE.stop - 1,
        description="How many days an administrator can restore a deleted project before it "
        "may be purged (F121).",
    )
    new_account_groups: list[str] = Field(
        description="The IDs of the installation groups every new account joins when it first "
        "becomes active (F133)."
    )
    access_requests: bool = Field(
        description="People may ask for a permission they lack where they meet the refusal (GS-8)."
    )
    account_limit: PositiveInt | None = Field(
        description="How many accounts the installation holds before sign-ups and invitations "
        "make no more; None: no limit. Existing accounts are never affected."
    )
    reasoning_levels: list[ReasoningLevelBody] = Field(
        description="The reasoning level per agent for Runs and people that leave it at "
        "Standard; one per agent. Applied only where the agent offers it."
    )

    @field_validator("reasoning_levels", mode="after")
    @classmethod
    def _one_level_per_agent(cls, levels: list[ReasoningLevelBody]) -> list[ReasoningLevelBody]:
        if len({level.agent_id for level in levels}) != len(levels):
            message = "names an agent twice"
            raise ValueError(message)
        return levels

    @classmethod
    def of(cls, settings: InstallationSettings) -> Self:
        return cls(
            member_project_limit=settings.member_project_limit,
            creator_curates=settings.creator_curates,
            new_projects=ProjectRulesBody.of(settings.new_projects),
            deleted_project_restore_days=settings.deleted_project_restore_days,
            new_account_groups=sorted(str(group) for group in settings.new_account_groups),
            access_requests=settings.access_requests,
            account_limit=settings.account_limit,
            reasoning_levels=[
                ReasoningLevelBody.of(level) for level in settings.reasoning_levels or ()
            ],
        )

    def domain(self) -> InstallationSettings:
        """The settings as chosen; the retired ones are carried over by the service."""
        return InstallationSettings(
            members_create_projects=False,
            member_project_limit=self.member_project_limit,
            creator_curates=self.creator_curates,
            new_projects=self.new_projects.domain(),
            server_key_groups=frozenset(),
            deleted_project_restore_days=self.deleted_project_restore_days,
            new_account_groups=frozenset(GroupId.parse(group) for group in self.new_account_groups),
            access_requests=self.access_requests,
            account_limit=self.account_limit,
            reasoning_levels=tuple(level.domain() for level in self.reasoning_levels),
        )


class HistoryGroupBody(ResponseBody):
    group_id: str
    name: str


def rule_groups_body(names: Mapping[GroupId, str]) -> list[HistoryGroupBody]:
    return [
        HistoryGroupBody(group_id=str(group_id), name=name)
        for group_id, name in sorted(names.items(), key=lambda item: str(item[0]))
    ]


class RuleChangeBody(ResponseBody):
    actor: PersonBody | None = Field(description="None for a record DMW made at start-up.")
    at: datetime
    reason: str = Field(description="Empty for the project's first record, from the defaults.")
    rules_before: ProjectRulesBody | None = Field(
        default=None, description="The rules before this change; None for the project's first."
    )
    rules_after: ProjectRulesBody | None = Field(
        default=None, description="The rules this change set, the whole set."
    )
    rule_groups: list[HistoryGroupBody] = Field(
        default_factory=list,
        description="The project's groups the rules before and after name, by their names then.",
    )
    group_removed: bool = Field(
        default=False,
        description="The change is the removal of the group the rule names, by `actor` at `at`: "
        "since then new members join Readers. Its `reason` is empty.",
    )

    @classmethod
    def of(cls, change: RuleChange, names: dict[UserId, str]) -> Self:
        return cls(
            actor=_person_or_none(change.actor, names),
            at=change.at,
            reason=change.reason,
            rules_before=None
            if change.values.before is None
            else ProjectRulesBody.of(change.values.before),
            rules_after=ProjectRulesBody.of(change.values.after),
            rule_groups=rule_groups_body(change.values.group_names),
            group_removed=change.group_removed,
        )


class ProjectSettingsBody(ResponseBody):
    rules: ProjectRulesBody
    last_changes: dict[ProjectRuleName, RuleChangeBody]
    installation: InstallationSettingsValuesBody = Field(
        description="What the installation sets for every project, read-only here."
    )
    curatable_item_kinds: list[str] = Field(
        description="Every kind a curator assignment can name, as modules B and D register them."
    )
    large_batch_pilot_above_when_on: int = Field(
        default=LARGE_BATCH_PILOT_ABOVE_WHEN_ON,
        description="The value `large_batch_pilot_above` takes when the project switches it on.",
    )


class ProjectSettingsChangeBody(RequestBody):
    rules: ProjectRulesBody
    reason: str = Field(min_length=1, max_length=REASON_MAXIMUM_LENGTH)


class InstallationSettingsRecordBody(ResponseBody):
    settings: InstallationSettingsValuesBody
    changed: list[InstallationSettingName]
    reason: str
    actor: PersonBody | None = Field(description="None for the first start's record.")
    at: datetime


class InstallationCapacityBody(ResponseBody):
    """The two fail-safes before new accounts, projects and uploads, as they stand now."""

    accounts: int = Field(
        description="People's accounts that count against the limit: waiting for approval or "
        "active."
    )
    account_limit: PositiveInt | None
    free_disk_bytes: int = Field(
        description="Free space on the data volume, read now, less what writes in "
        "progress are promised."
    )
    minimum_free_disk_bytes: int = Field(
        description="The floor it keeps free (`content.hosting.minimum_free_disk_bytes`)."
    )
    registration_closed_because: RegistrationClosure | None

    @classmethod
    def of(cls, capacity: InstallationCapacity) -> Self:
        return cls(
            accounts=capacity.accounts,
            account_limit=capacity.account_limit,
            free_disk_bytes=capacity.volume.free_bytes,
            minimum_free_disk_bytes=capacity.volume.minimum_free_bytes,
            registration_closed_because=capacity.registration_closure,
        )


class InstallationSettingsChangeBody(RequestBody):
    settings: InstallationSettingsValuesBody
    reason: str = Field(min_length=1, max_length=REASON_MAXIMUM_LENGTH)


@settings_router.get(
    "/projects/{project_id}/settings",
    summary="The project's rules, who changed each last, and the installation's defaults",
    responses=_PROJECT_RESPONSES,
)
async def read_project_settings(
    project_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> ProjectSettingsBody:
    rules = await accounts.project_settings.rules(principal, ProjectId.parse(project_id))
    return await _project_settings_body(accounts, rules)


@settings_router.put(
    "/projects/{project_id}/settings",
    summary="Replace the project's rules, with a reason",
    responses={**_PROJECT_RESPONSES, 422: _INVALID_CHANGE},
)
async def change_project_settings(
    project_id: str,
    body: ProjectSettingsChangeBody,
    principal: CurrentPrincipal,
    accounts: Accounts,
) -> ProjectSettingsBody:
    rules = await accounts.project_settings.change(
        principal, ProjectId.parse(project_id), body.rules.domain(), reason=body.reason
    )
    return await _project_settings_body(accounts, rules)


@settings_router.get(
    "/accounts/installation-settings",
    summary="The installation's settings records, oldest first; the last is in force",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def read_installation_settings(
    principal: CurrentPrincipal,
    accounts: Accounts,
    limit: Annotated[int, Query(ge=1, le=MAXIMUM_HISTORY_LIMIT)] = DEFAULT_HISTORY_LIMIT,
) -> list[InstallationSettingsRecordBody]:
    records = await accounts.installation_settings.history(principal, limit=limit)
    return await _records_body(accounts, records)


@settings_router.get(
    "/accounts/installation-capacity",
    summary="Accounts against their limit and the data volume's free space (administrators)",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def read_installation_capacity(
    principal: CurrentPrincipal, accounts: Accounts
) -> InstallationCapacityBody:
    return InstallationCapacityBody.of(await accounts.installation_settings.capacity(principal))


@settings_router.put(
    "/accounts/installation-settings",
    summary="Replace the installation's settings, with a reason (administrators)",
    responses={**AUTHENTICATED_ROUTE_RESPONSES, 422: _INVALID_CHANGE},
)
async def change_installation_settings(
    body: InstallationSettingsChangeBody, principal: CurrentPrincipal, accounts: Accounts
) -> list[InstallationSettingsRecordBody]:
    await accounts.installation_settings.change(
        principal, body.settings.domain(), reason=body.reason
    )
    records = await accounts.installation_settings.history(principal, limit=DEFAULT_HISTORY_LIMIT)
    return await _records_body(accounts, records)


async def _project_settings_body(
    accounts: AccountsModule, rules: ProjectRules
) -> ProjectSettingsBody:
    names = await display_names(
        accounts,
        [change.actor for change in rules.last_changes.values() if change.actor is not None],
    )
    return ProjectSettingsBody(
        rules=ProjectRulesBody.of(rules.settings),
        last_changes={
            name: RuleChangeBody.of(change, names) for name, change in rules.last_changes.items()
        },
        installation=InstallationSettingsValuesBody.of(rules.installation),
        curatable_item_kinds=[kind.name for kind in rules.curatable_item_kinds],
    )


async def _records_body(
    accounts: AccountsModule, records: list[InstallationSettingsRecord]
) -> list[InstallationSettingsRecordBody]:
    names = await display_names(
        accounts, [record.actor for record in records if record.actor is not None]
    )
    return [
        InstallationSettingsRecordBody(
            settings=InstallationSettingsValuesBody.of(record.settings),
            changed=sorted(record.changed),
            reason=record.reason,
            actor=_person_or_none(record.actor, names),
            at=record.at,
        )
        for record in records
    ]


def _person_or_none(user_id: UserId | None, names: dict[UserId, str]) -> PersonBody | None:
    return person_body(user_id, names) if user_id is not None else None
