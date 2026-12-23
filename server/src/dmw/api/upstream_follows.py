"""Pinned upstream modules follow their repository in the background (Johannes, 30 Nov 10:40:
"we need a way to get results for modelling in DMW and PR to the github"; 09:54: DMW
"handles as much as possible in the background")
(design: Daniel's ontology loop, gap 4).

Every `upstream_follow_interval_seconds`, for each project whose pins follow a branch or tag,
module B reads it and, when it names a commit the pins don't, proposes the pin update as one
change set (`UpstreamImports.proposed_update`). The installation proposes, as it does the DMW
library's updates; it never merges: the project's curators review the change set with what
it affects, under the project's merge rules. Whatever fails for one project or repository is
logged by its facts, never its text, and the check goes on; it is read again at the next.
When the server stops, a running check is cancelled: `git` is killed with what it started
and the read's quarantine removed on the way out (`run_git`, `UpstreamReads`), within
`SHUTDOWN_GRACE_SECONDS`.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import TYPE_CHECKING, Final

from dmw.kernel.data_volume import storage_low
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.remote_addresses import shown_remote
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.accounts import AccountsModule
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView

_logger: Final = logging.getLogger(__name__)
_LOGGED_DETAILS: Final = ("rule", "reason", "modules", "pinned_commits", "commit")
"""The refusals' facts a log carries: which rule, why a read failed, which modules and
commits; no address."""
SHUTDOWN_GRACE_SECONDS: Final = 30
"""How long a stopping server waits for a cancelled check to clean up."""


async def follow_upstream_modules(
    accounts: AccountsModule, content: ContentModule, stop: asyncio.Event | None = None
) -> tuple[ChangeSetView, ...]:
    """One check of every project's followed upstream repositories, as the installation; the
    change sets it proposed or found proposed for the commits read. Once `stop` is set, no
    `git` starts, so a stopping server reads no further repository. Those the data volume has
    no room for are told in one line for the whole check."""
    installation = await accounts.installation.principal()
    proposals: list[ChangeSetView] = []
    without_room = 0
    for project in await accounts.projects.list_visible(installation):
        fields: dict[str, JsonValue] = {"project": str(project.id)}
        try:
            if await content.project_content.find_project_content(project.id) is None:
                continue
            version = await content.project_content.latest_version(project.id)
            followed = await content.upstream_imports.followed(version)
        except Exception as error:  # noqa: BLE001 - one project's failure stops only it
            _not_followed(error, fields)
            continue
        for repository in followed:
            shown = {**fields, "repository": shown_remote(repository.repository)}
            try:
                proposed = await content.upstream_imports.proposed_update(
                    project.id, version, repository, actor=installation.user_id, stop=stop
                )
            except Exception as error:  # noqa: BLE001 - one repository's failure stops only it
                if isinstance(error, DmwError) and error.code is ErrorCode.STORAGE_LOW:
                    without_room += 1
                    continue
                _not_followed(error, shown)
                continue
            if proposed is not None:
                proposals.append(proposed)
                _logger.info(
                    "A newer upstream version of pinned modules is proposed",
                    extra=log_fields(change_set=str(proposed.record.change_set_id), **shown),
                )
    if without_room:
        _not_followed(storage_low(), {"repositories": without_room})
    return tuple(proposals)


def _not_followed(error: Exception, fields: dict[str, JsonValue]) -> None:
    """A failure's kind and its structured facts; never its text or traceback, which may
    name an address as the pins write it, credentials included."""
    facts: dict[str, JsonValue] = {"error_type": type(error).__name__}
    if isinstance(error, DmwError):
        details = error.details or {}
        facts |= {"error_code": error.code.identifier}
        facts |= {name: details[name] for name in _LOGGED_DETAILS if name in details}
    _logger.warning(
        "A pinned upstream repository was not followed", extra=log_fields(**facts, **fields)
    )


async def run_upstream_follows_in_background(
    accounts: AccountsModule, content: ContentModule, stop: asyncio.Event, *, interval_seconds: int
) -> None:
    """Check every `interval_seconds` until `stop` is set, the first an interval after the
    start, while the DMW library installs; 0 checks never. A check still running when
    `stop` is set is cancelled and given `SHUTDOWN_GRACE_SECONDS` to clean up."""
    if interval_seconds == 0:
        return
    while True:
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=interval_seconds)
        if stop.is_set():
            return
        check = asyncio.create_task(follow_upstream_modules(accounts, content, stop))
        stopping = asyncio.create_task(stop.wait())
        try:
            await asyncio.wait({check, stopping}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            stopping.cancel()
        if not check.done():
            check.cancel()
            _, unfinished = await asyncio.wait({check}, timeout=SHUTDOWN_GRACE_SECONDS)
            if unfinished:
                _logger.warning("A cancelled upstream check did not end within its grace")
            return
        if not check.cancelled() and (error := check.exception()) is not None:
            _logger.warning(
                "Following pinned upstream modules failed; trying again later",
                extra=log_fields(error_type=type(error).__name__),
            )
