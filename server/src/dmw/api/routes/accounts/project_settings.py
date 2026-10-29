"""A project's rules and the installation's settings (accounts.md ST-1): read them
with who changed them last, and replace them with a reason. As GitHub and GitLab do it,
the installation sets defaults and limits, and each project chooses within them.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from datetime import datetime
from typing import Annotated, Final, Self

from fastapi import APIRouter, Query
from pydantic import Field, PositiveInt, model_validator

from dmw.accounts import (
    DELETED_PROJECT_RESTORE_DAYS_RANGE,
    REASON_MAXIMUM_LENGTH,
    AccountsModule,
    GroupId,
    InstallationSettingName,
    InstallationSettings,
    InstallationSettingsRecord,
    MergeRule,
    ProjectRole,
    ProjectRuleName,
    ProjectRules,
    ProjectSettings,
)
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.accounts.permission_history import PersonBody, display_names, person_body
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

    new_member_role: ProjectRole
    merge_rules: dict[ChangeKind, MergeRuleBody] = Field(
        description="One rule per kind of change (ADR-0028)."
    )
    personal_skills_in_shared_threads: bool
    publish_to_researchspace: bool
    pinning_projects: list[str] | None = Field(
        description="If the project is a library, the IDs of the projects that may pin it "
        "(JD-2); None: every project, by whoever can read the library."
    )
    release_roles: list[ProjectRole] = Field(
        description="The project roles that may make releases (F17, built provisionally)."
    )
    memory_keep_roles: list[ProjectRole] = Field(
        description="The project roles that may keep project memories (ADR-0031 D5, built "
        "provisionally)."
    )
    memory_edit_roles: list[ProjectRole] = Field(
        description="The project roles that may edit, retire, restore and delete any project "
        "memory; its owner always may (built provisionally)."
    )
    memory_approve_roles: list[ProjectRole] = Field(
        description="The project roles that may confirm or discard proposed project memories "
        "(built provisionally)."
    )
    server_key_groups: list[str] = Field(
        description="The IDs of the groups whose members run agent turns here on the server's "
        "paid API keys; only groups the installation approved (MA-C4, Q-SK-1, built "
        "provisionally)."
    )
    installation_merges_system_changes: bool = Field(
        description="The installation merges its own system change here, such as a move to a "
        "new DMW process ontology release; off, the change waits for the project's curators "
        "(MA-C1, built provisionally)."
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
            new_member_role=settings.new_member_role,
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
            release_roles=sorted(settings.release_roles),
            memory_keep_roles=sorted(settings.memory_keep_roles),
            memory_edit_roles=sorted(settings.memory_edit_roles),
            memory_approve_roles=sorted(settings.memory_approve_roles),
            server_key_groups=sorted(str(group) for group in settings.server_key_groups),
            installation_merges_system_changes=settings.installation_merges_system_changes,
        )

    def domain(self) -> ProjectSettings:
        return ProjectSettings(
            new_member_role=self.new_member_role,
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
            release_roles=frozenset(self.release_roles),
            memory_keep_roles=frozenset(self.memory_keep_roles),
            memory_edit_roles=frozenset(self.memory_edit_roles),
            memory_approve_roles=frozenset(self.memory_approve_roles),
            server_key_groups=frozenset(GroupId.parse(group) for group in self.server_key_groups),
            installation_merges_system_changes=self.installation_merges_system_changes,
        )


class InstallationSettingsValuesBody(RequestBody):
    members_create_projects: bool
    member_project_limit: PositiveInt | None = Field(description="None: no limit.")
    creator_curates: bool
    new_projects: ProjectRulesBody
    server_key_groups: list[str] = Field(
        description="The IDs of the installation groups account administrators approved for "
        "the server's paid API keys; projects name only these (Q-SK-1, built provisionally)."
    )
    deleted_project_restore_days: int = Field(
        ge=DELETED_PROJECT_RESTORE_DAYS_RANGE.start,
        le=DELETED_PROJECT_RESTORE_DAYS_RANGE.stop - 1,
        description="How many days an administrator can restore a deleted project before it "
        "may be purged (F121, built provisionally).",
    )

    @classmethod
    def of(cls, settings: InstallationSettings) -> Self:
        return cls(
            members_create_projects=settings.members_create_projects,
            member_project_limit=settings.member_project_limit,
            creator_curates=settings.creator_curates,
            new_projects=ProjectRulesBody.of(settings.new_projects),
            server_key_groups=sorted(str(group) for group in settings.server_key_groups),
            deleted_project_restore_days=settings.deleted_project_restore_days,
        )

    def domain(self) -> InstallationSettings:
        return InstallationSettings(
            members_create_projects=self.members_create_projects,
            member_project_limit=self.member_project_limit,
            creator_curates=self.creator_curates,
            new_projects=self.new_projects.domain(),
            server_key_groups=frozenset(GroupId.parse(group) for group in self.server_key_groups),
            deleted_project_restore_days=self.deleted_project_restore_days,
        )


class RuleChangeBody(ResponseBody):
    actor: PersonBody | None = Field(description="None for a record DMW made at start-up.")
    at: datetime
    reason: str = Field(description="Empty for the project's first record, from the defaults.")


class ProjectSettingsBody(ResponseBody):
    rules: ProjectRulesBody
    last_changes: dict[ProjectRuleName, RuleChangeBody]
    installation: InstallationSettingsValuesBody = Field(
        description="What the installation sets for every project, read-only here."
    )
    curatable_item_kinds: list[str] = Field(
        description="Every kind a curator assignment can name, as modules B and D register them."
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
            name: RuleChangeBody(
                actor=_person_or_none(change.actor, names), at=change.at, reason=change.reason
            )
            for name, change in rules.last_changes.items()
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
