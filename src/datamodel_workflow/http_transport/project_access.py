"""Injected project authorization at HTTP boundaries."""

from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import Depends

from datamodel_workflow.projects.permissions import Permission
from .auth_dependencies import get_current_user
from .errors import domain_errors

ProjectAuthorizer = Callable[[str, Permission], Awaitable[None]]


def project_permission_dependency(
    permission: Permission,
    authorize: ProjectAuthorizer | None,
) -> Callable[..., Awaitable[None]]:
    if authorize is None:

        async def unmanaged() -> None:
            return None

        return unmanaged

    async def checked(user: dict[str, Any] = Depends(get_current_user)) -> None:
        with domain_errors():
            await authorize(str(user["_id"]), permission)

    return checked
