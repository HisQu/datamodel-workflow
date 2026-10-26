"""HTTP routes of accounts and projects (module A): `/api/accounts/...` and
`/api/projects/...`."""

from __future__ import annotations

from typing import Final

from dmw.api.routes.accounts.companion_sign_in import companion_sign_in_router
from dmw.api.routes.accounts.dependencies import CurrentPrincipal
from dmw.api.routes.accounts.invitations import invitations_router
from dmw.api.routes.accounts.permission_history import permission_history_router
from dmw.api.routes.accounts.preferences import preferences_router
from dmw.api.routes.accounts.project_settings import project_settings_router
from dmw.api.routes.accounts.projects import projects_router
from dmw.api.routes.accounts.registration import registration_router
from dmw.api.routes.accounts.sessions import sessions_router
from dmw.api.routes.accounts.users import users_router

ACCOUNTS_ROUTERS: Final = (
    sessions_router,
    registration_router,
    invitations_router,
    preferences_router,
    users_router,
    projects_router,
    permission_history_router,
    project_settings_router,
    companion_sign_in_router,
)

__all__ = ["ACCOUNTS_ROUTERS", "CurrentPrincipal"]
