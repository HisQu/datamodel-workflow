"""Pinned upstream modules follow their repository in the background (Johannes, 30 Nov 10:40:
"we need a way to get results for modelling in DMW and PR to the github"; 09:54: DMW
"handles as much as possible in the background"). Built provisionally 2026-11-30, awaiting
acceptance (design: Daniel's ontology loop, gap 4).

Every `upstream_follow_interval_seconds`, for each project whose pins follow a branch or tag,
module B reads it and, when it names a commit the pins don't, proposes the pin update as one
change set (`UpstreamImports.proposed_update`). The installation proposes, as it does the DMW
library's updates; it never merges: the project's curators review the change set with what
it affects, under the project's merge rules. A repository that fails to read, or a change that
would drop an edit made in DMW, is logged and read again at the next check.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView

_logger: Final = logging.getLogger(__name__)


async def follow_upstream_modules(
    accounts: AccountsModule, content: ContentModule
) -> tuple[ChangeSetView, ...]:
    """One check of every project's followed upstream repositories, as the installation; the
    change sets it proposed or found proposed for the commits read."""
    installation = await accounts.installation.principal()
    proposals: list[ChangeSetView] = []
    for project in await accounts.projects.list_visible(installation):
        if await content.project_content.find_project_content(project.id) is None:
            continue
        version = await content.project_content.latest_version(project.id)
        for followed in await content.upstream_imports.followed(version):
            fields = {"project": str(project.id), "repository": followed.repository}
            try:
                proposed = await content.upstream_imports.proposed_update(
                    project.id, version, followed, actor=installation.user_id
                )
            except DmwError as error:
                _logger.warning(
                    "A pinned upstream repository was not followed",
                    extra=log_fields(
                        error_code=error.code.identifier,
                        rule=(error.details or {}).get("rule"),
                        reason=str(error),
                        **fields,
                    ),
                )
                continue
            if proposed is not None:
                proposals.append(proposed)
                _logger.info(
                    "A newer upstream version of pinned modules is proposed",
                    extra=log_fields(change_set=str(proposed.record.change_set_id), **fields),
                )
    return tuple(proposals)


async def run_upstream_follows_in_background(
    accounts: AccountsModule, content: ContentModule, stop: asyncio.Event, *, interval_seconds: int
) -> None:
    """Check every `interval_seconds` until `stop` is set, the first an interval after the
    start, while the DMW library installs; 0 checks never. A failed check is logged and
    tried again at the next."""
    if interval_seconds == 0:
        return
    while True:
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=interval_seconds)
        if stop.is_set():
            return
        try:
            await follow_upstream_modules(accounts, content)
        except Exception:
            _logger.exception("Following pinned upstream modules failed; trying again later")
