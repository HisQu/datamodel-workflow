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
from urllib.parse import urlsplit, urlunsplit

from dmw.kernel.errors import DmwError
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


async def follow_upstream_modules(
    accounts: AccountsModule, content: ContentModule, stop: asyncio.Event | None = None
) -> tuple[ChangeSetView, ...]:
    """One check of every project's followed upstream repositories, as the installation; the
    change sets it proposed or found proposed for the commits read. A project that fails is
    logged and the check goes on; once `stop` is set, no further repository is read."""
    installation = await accounts.installation.principal()
    proposals: list[ChangeSetView] = []
    for project in await accounts.projects.list_visible(installation):
        try:
            if await content.project_content.find_project_content(project.id) is None:
                continue
            version = await content.project_content.latest_version(project.id)
            followed = await content.upstream_imports.followed(version)
        except DmwError as error:
            _not_followed(error, project=str(project.id))
            continue
        for repository in followed:
            if stop is not None and stop.is_set():
                return tuple(proposals)
            fields: dict[str, JsonValue] = {
                "project": str(project.id),
                "repository": _shown(repository.repository),
            }
            try:
                proposed = await content.upstream_imports.proposed_update(
                    project.id, version, repository, actor=installation.user_id
                )
            except DmwError as error:
                _not_followed(error, **fields)
                continue
            if proposed is not None:
                proposals.append(proposed)
                _logger.info(
                    "A newer upstream version of pinned modules is proposed",
                    extra=log_fields(change_set=str(proposed.record.change_set_id), **fields),
                )
    return tuple(proposals)


def _not_followed(error: DmwError, **fields: JsonValue) -> None:
    """A refusal's code and its structured facts; never its text, which may name an address
    as the pins write it."""
    details = error.details or {}
    facts = {name: details[name] for name in _LOGGED_DETAILS if name in details}
    _logger.warning(
        "A pinned upstream repository was not followed",
        extra=log_fields(error_code=error.code.identifier, **facts, **fields),
    )


def _shown(address: str) -> str:
    """`address` as a log may show it: without user information, query or fragment."""
    parts = urlsplit(address)
    host = parts.hostname or ""
    if parts.port is not None:
        host = f"{host}:{parts.port}"
    return urlunsplit((parts.scheme, host, parts.path, "", ""))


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
            await follow_upstream_modules(accounts, content, stop)
        except Exception:
            _logger.exception("Following pinned upstream modules failed; trying again later")
