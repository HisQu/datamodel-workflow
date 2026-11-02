"""A walk job's own keychain for the connectors it pairs on its Linux host (job_body.py).

The connector keeps its pairing key only in the OS keychain (connector/src/secrets/), which on
Linux is the Secret Service. A job never uses the account's own session or keyring: keychain.sh
starts a private D-Bus session and a GNOME Keyring, unlocked with a password made for the job and
never printed, and the connectors reach it through the bus address this gives them. The keyring's
files stay under the job's folder; its sockets go in a short private folder of the job's own in
/tmp, since a socket's path may not pass 108 bytes and a fleet job's folder is deeper than that
(dmw-sandbox-real-agent-run-a-and-1-07c01b2f-3d90, 2 Nov: "Socket name too long"). Leaving the
`with` block stops both and removes that folder by its exact path."""

from __future__ import annotations

import contextlib
import os
import secrets
import shutil
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING, Final

from . import SandboxError
from .stack import Service

if TYPE_CHECKING:
    from collections.abc import Iterator

SCRIPT: Final = Path(__file__).with_name("keychain.sh")
READY_SECONDS: Final = 60
# A short root for the sockets, whatever TMPDIR the fleet gives the job.
SOCKETS_ROOT: Final = "/tmp"  # noqa: S108 - a private folder of the job's own, made by mkdtemp


@contextlib.contextmanager
def private_keychain(folder: Path, log: Path) -> Iterator[dict[str, str]]:
    """The variables a connector needs to reach the job's own Secret Service, while it runs."""
    folder.mkdir(parents=True, exist_ok=True)
    sockets = Path(tempfile.mkdtemp(prefix="dmw-kc-", dir=SOCKETS_ROOT))
    environment = {
        **os.environ,
        "KEYCHAIN_PASSWORD": secrets.token_urlsafe(24),
        "KEYCHAIN_SOCKETS": str(sockets),
    }
    try:
        service = Service(["sh", str(SCRIPT), str(folder)], folder, environment, log)
        try:
            deadline = time.monotonic() + READY_SECONDS
            while not ready(log):
                if not service.running() or time.monotonic() > deadline:
                    message = f"the job's keychain did not start; see {log.name}"
                    raise SandboxError(message)
                time.sleep(0.5)
            yield {"DBUS_SESSION_BUS_ADDRESS": f"unix:path={sockets / 'bus'}"}
        finally:
            service.stop()
    finally:
        shutil.rmtree(sockets, ignore_errors=True)


def ready(log: Path) -> bool:
    """Whether keychain.sh has said its Secret Service answers."""
    return log.is_file() and "READY" in log.read_text(encoding="utf-8", errors="replace")
