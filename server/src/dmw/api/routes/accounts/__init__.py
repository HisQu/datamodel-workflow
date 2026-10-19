"""HTTP routes of accounts and projects (module A): `/accounts/...` and `/projects/...`."""

from __future__ import annotations

from typing import Final

from dmw.api.routes.accounts.dependencies import CurrentPrincipal
from dmw.api.routes.accounts.invitations import invitations_router
from dmw.api.routes.accounts.projects import projects_router
from dmw.api.routes.accounts.sessions import sessions_router
from dmw.api.routes.accounts.users import users_router

ACCOUNTS_ROUTERS: Final = (sessions_router, invitations_router, users_router, projects_router)

__all__ = ["ACCOUNTS_ROUTERS", "CurrentPrincipal"]
