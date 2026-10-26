"""A project's rules (accounts.md PS-1): read them with their defaults and last change,
and change one with a reason. Also the installation-wide switches, read-only (PS-4).
Built provisionally, awaiting acceptance: the first rule decides who may merge.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from datetime import datetime
from typing import Final

from fastapi import APIRouter
from pydantic import Field

from dmw.accounts import (
    MAXIMUM_REASON_CHARACTERS,
    AccountsModule,
    ProjectSettingName,
    ProjectSettingState,
)
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.accounts.permission_history import PersonBody
from dmw.api.routes.accounts.requests import RequestBody
from dmw.api.routes.accounts.responses import ResponseBody
from dmw.kernel.ids import ProjectId

project_settings_router = APIRouter(prefix="/projects", tags=["projects"])

_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    404: problem_response_documentation("`resource_not_found`: no such project."),
}


class SettingChangeBody(ResponseBody):
    actor: PersonBody | None
    at: datetime
    reason: str


class ProjectSettingBody(ResponseBody):
    name: ProjectSettingName
    value: str
    installation_default: str
    last_change: SettingChangeBody | None = Field(
        description="None while the rule has never been changed in this project."
    )


class InstallationSwitchesBody(ResponseBody):
    """What the installation sets for every project (`[accounts.member_permissions]`)."""

    members_create_projects: bool
    member_project_limit: int | None = Field(description="None: no limit.")
    creator_curates: bool


class ProjectSettingsBody(ResponseBody):
    rules: list[ProjectSettingBody]
    installation: InstallationSwitchesBody


class SettingChangeRequestBody(RequestBody):
    value: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=1, max_length=MAXIMUM_REASON_CHARACTERS)


@project_settings_router.get(
    "/{project_id}/settings",
    summary="The project's rules with their defaults and last change, and the installation's",
    responses=_RESPONSES,
)
async def read_project_settings(
    project_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> ProjectSettingsBody:
    states = await accounts.project_settings.list_settings(principal, ProjectId.parse(project_id))
    return await _settings_body(accounts, states)


@project_settings_router.put(
    "/{project_id}/settings/{name}",
    summary="Change one project rule, with a reason",
    responses={
        **_RESPONSES,
        422: problem_response_documentation(
            "`invalid_value`: an unknown value, the value already in force, or no reason."
        ),
    },
)
async def change_project_setting(
    project_id: str,
    name: ProjectSettingName,
    body: SettingChangeRequestBody,
    principal: CurrentPrincipal,
    accounts: Accounts,
) -> ProjectSettingsBody:
    states = await accounts.project_settings.change(
        principal, ProjectId.parse(project_id), name, value=body.value, reason=body.reason
    )
    return await _settings_body(accounts, states)


async def _settings_body(
    accounts: AccountsModule, states: list[ProjectSettingState]
) -> ProjectSettingsBody:
    actors = {
        state.last_change.actor
        for state in states
        if state.last_change is not None and state.last_change.actor is not None
    }
    names = await accounts.users.display_names(actors)
    member_permissions = accounts.settings.member_permissions
    return ProjectSettingsBody(
        rules=[
            ProjectSettingBody(
                name=state.name,
                value=state.value.value,
                installation_default=state.installation_default.value,
                last_change=(
                    None
                    if state.last_change is None
                    else SettingChangeBody(
                        actor=(
                            None
                            if state.last_change.actor is None
                            else PersonBody(
                                user_id=str(state.last_change.actor),
                                display_name=names.get(state.last_change.actor),
                            )
                        ),
                        at=state.last_change.at,
                        reason=state.last_change.reason,
                    )
                ),
            )
            for state in states
        ],
        installation=InstallationSwitchesBody(
            members_create_projects=member_permissions.create_projects,
            member_project_limit=member_permissions.project_limit,
            creator_curates=member_permissions.creator_curates,
        ),
    )
