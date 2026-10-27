"""A project's first content from the installation's libraries for new projects (F16,
ADR-0021): module A says which libraries and admits their pins, module B writes them.
Built provisionally 2026-10-27, awaiting acceptance.

A new project gets them at its creation; an older project without content gets them on
request, the same way (`POST /projects/{id}/content/new-project-libraries`). The pins are
admitted as the administrator's who chose the libraries (JD-2): the person asking may not
be able to read a library, and a project's members read what is pinned into it.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.content import ContentModule
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import CollectionVersionRef

_logger: Final = logging.getLogger(__name__)
NEW_PROJECT_LIBRARIES_KIND: Final = "new_project_libraries"


async def pin_new_project_libraries(
    accounts: AccountsModule, content: ContentModule, project_id: ProjectId, actor: UserId
) -> CollectionVersionRef:
    """Pin the installation's libraries for new projects into a project whose content holds
    no items yet, with a copy of each starter. `RESOURCE_NOT_FOUND` (`resource_kind:
    new_project_libraries`) if the installation names none or whoever chose them is no
    longer an active account; `RESOURCE_ALREADY_EXISTS` if the project's content holds
    items, whose pins change by change set; otherwise what admission and planning raise."""
    settings = await accounts.installation_settings.in_force()
    admitted_by = settings.new_project_libraries_admitted_by
    administrator = (
        None
        if admitted_by is None or not settings.new_project_libraries
        else await accounts.users.active_principal(admitted_by)
    )
    if administrator is None:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "The installation names no libraries for new projects that an active "
            "administrator chose.",
            details={"resource_kind": NEW_PROJECT_LIBRARIES_KIND},
        )

    async def admit_pins(libraries: frozenset[ProjectId]) -> None:
        await accounts.project_settings.require_pinnable(administrator, project_id, libraries)

    started = await content.project_starts.start(
        project_id, settings.new_project_libraries, actor=actor, admit_pins=admit_pins
    )
    if started is None:
        raise DmwError(
            ErrorCode.RESOURCE_ALREADY_EXISTS,
            "The project's content holds items already; its library pins change by change set.",
            details={"resource_kind": "project_content", "project_id": str(project_id)},
        )
    return started


async def start_new_project(
    accounts: AccountsModule, content: ContentModule, project_id: ProjectId, creator: UserId
) -> None:
    """A project just created gains the libraries for new projects. If that fails, the
    project stands without content, as before, and the failure is logged; an installation
    that names none is no failure."""
    try:
        await pin_new_project_libraries(accounts, content, project_id, creator)
    except DmwError as error:
        if (
            error.details.get("resource_kind") == NEW_PROJECT_LIBRARIES_KIND
            and not (await accounts.installation_settings.in_force()).new_project_libraries
        ):
            return
        _logger.warning(
            "The libraries for new projects were not pinned into the new project",
            extra=log_fields(error_code=error.code.identifier, project=str(project_id)),
        )
