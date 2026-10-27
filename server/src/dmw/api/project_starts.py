"""A new project's first content, from the installation's libraries for new projects (F16,
ADR-0021): module A says which libraries and admits their pins, module B writes them.
Built provisionally 2026-10-27, awaiting acceptance.

The pins are admitted as the administrator's who chose the libraries (JD-2): a new
project's creator may not be able to read a library, and its members read what is pinned
into it. If the start fails, the project stands without content, as before; its members
pin libraries by change set.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.content import ContentModule
    from dmw.kernel.ids import ProjectId, UserId

_logger: Final = logging.getLogger(__name__)


async def start_new_project(
    accounts: AccountsModule, content: ContentModule, project_id: ProjectId, creator: UserId
) -> None:
    """Pin the installation's libraries for new projects into the project just created."""
    settings = await accounts.installation_settings.in_force()
    admitted_by = settings.new_project_libraries_admitted_by
    if not settings.new_project_libraries or admitted_by is None:
        return
    administrator = await accounts.users.active_principal(admitted_by)
    if administrator is None:
        _logger.warning(
            "The libraries for new projects were not pinned: whoever chose them is no longer "
            "an active account",
            extra=log_fields(project=str(project_id)),
        )
        return

    async def admit_pins(libraries: frozenset[ProjectId]) -> None:
        await accounts.project_settings.require_pinnable(administrator, project_id, libraries)

    try:
        await content.project_starts.start(
            project_id, settings.new_project_libraries, actor=creator, admit_pins=admit_pins
        )
    except DmwError as error:
        _logger.warning(
            "The libraries for new projects were not pinned into the new project",
            extra=log_fields(error_code=error.code.identifier, project=str(project_id)),
        )
