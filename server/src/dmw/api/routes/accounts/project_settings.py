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
    REASON_MAXIMUM_LENGTH,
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
from dmw.api.routes.accounts.permission_history import PersonBody, display_names, person_body
from dmw.api.routes.accounts.requests import RequestBody
from dmw.api.routes.accounts.responses import ResponseBody
from dmw.kernel.ids import ProjectId, UserId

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
    allowed_values: list[str] = Field(description="The values the rule takes, in order.")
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
    reason: str = Field(min_length=1, max_length=REASON_MAXIMUM_LENGTH)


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
    names = await display_names(
        accounts,
        [
            state.last_change.actor
            for state in states
            if state.last_change is not None and state.last_change.actor is not None
        ],
    )
    member_permissions = accounts.settings.member_permissions
    return ProjectSettingsBody(
        rules=[
            ProjectSettingBody(
                name=state.name,
                value=state.value.value,
                installation_default=state.installation_default.value,
                allowed_values=list(state.allowed_values),
                last_change=_change_body(state, names),
            )
            for state in states
        ],
        installation=InstallationSwitchesBody(
            members_create_projects=member_permissions.create_projects,
            member_project_limit=member_permissions.project_limit,
            creator_curates=member_permissions.creator_curates,
        ),
    )


def _change_body(state: ProjectSettingState, names: dict[UserId, str]) -> SettingChangeBody | None:
    change = state.last_change
    if change is None:
        return None
    return SettingChangeBody(
        actor=person_body(change.actor, names) if change.actor is not None else None,
        at=change.at,
        reason=change.reason,
    )
