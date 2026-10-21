"""Background retry of engine revocations that failed when an account was disabled
(ADR-0024: a failed remote revocation is recorded and retried)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule

_LOGGER: Final = logging.getLogger(__name__)


async def run_companion_revocation_retries(accounts: AccountsModule, stop: asyncio.Event) -> None:
    """Until `stop` is set, try the recorded revocations again every configured interval."""
    login = accounts.companion_login
    if login is None:
        return
    interval = accounts.settings.companion_identity.revocation_retry_seconds
    while not stop.is_set():
        try:
            await accounts.ensure_storage_ready()
            await login.retry_due_revocations()
        except DmwError:
            _LOGGER.warning("Retrying engine revocations failed; trying again later.")
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=interval)
