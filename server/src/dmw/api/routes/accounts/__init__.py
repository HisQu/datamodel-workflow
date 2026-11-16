"""HTTP routes of accounts and projects (module A): `/api/accounts/...`,
`/api/projects/...`, and `/api/dmw-library`, the library the projects pin."""

from __future__ import annotations

from typing import Final

from dmw.api.routes.accounts.access.routes import access_router
from dmw.api.routes.accounts.access_requests import access_requests_router
from dmw.api.routes.accounts.avatars import avatars_router
from dmw.api.routes.accounts.companion_sign_in import companion_sign_in_router
from dmw.api.routes.accounts.connector_setup import connector_setup_router
from dmw.api.routes.accounts.dependencies import CurrentPrincipal
from dmw.api.routes.accounts.external_connections import external_connections_router
from dmw.api.routes.accounts.invitations import invitations_router
from dmw.api.routes.accounts.join_links import join_links_router
from dmw.api.routes.accounts.permission_history import permission_history_router
from dmw.api.routes.accounts.preferences import preferences_router
from dmw.api.routes.accounts.project_lifecycle import (
    deleted_projects_router,
    project_deletion_router,
)
from dmw.api.routes.accounts.project_settings import settings_router
from dmw.api.routes.accounts.projects import dmw_library_router, projects_router
from dmw.api.routes.accounts.registration import registration_router
from dmw.api.routes.accounts.sessions import sessions_router
from dmw.api.routes.accounts.users import users_router

ACCOUNTS_ROUTERS: Final = (
    sessions_router,
    registration_router,
    invitations_router,
    join_links_router,
    preferences_router,
    connector_setup_router,
    avatars_router,
    users_router,
    projects_router,
    project_deletion_router,
    deleted_projects_router,
    dmw_library_router,
    access_router,
    access_requests_router,
    permission_history_router,
    settings_router,
    companion_sign_in_router,
    external_connections_router,
)

__all__ = ["ACCOUNTS_ROUTERS", "CurrentPrincipal"]
