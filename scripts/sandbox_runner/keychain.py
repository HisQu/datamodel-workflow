"""A walk job's own keychain for the connectors it pairs on its Linux host (job_body.py).

The connector keeps its pairing key only in the OS keychain (connector/src/secrets/), which on
Linux is the Secret Service. A job never uses the account's own session or keyring: keychain.sh
starts a private D-Bus session and a GNOME Keyring under the job's folder, unlocked with a
password made for the job and never printed, and the connectors reach it through the bus address
this gives them. Leaving the `with` block stops both, and the folder goes with the job's."""

from __future__ import annotations

import contextlib
import os
import secrets
import time
from pathlib import Path
from typing import TYPE_CHECKING, Final

from . import SandboxError
from .stack import Service

if TYPE_CHECKING:
    from collections.abc import Iterator

SCRIPT: Final = Path(__file__).with_name("keychain.sh")
READY_SECONDS: Final = 60


@contextlib.contextmanager
def private_keychain(folder: Path, log: Path) -> Iterator[dict[str, str]]:
    """The variables a connector needs to reach the job's own Secret Service, while it runs."""
    folder.mkdir(parents=True, exist_ok=True)
    environment = {**os.environ, "KEYCHAIN_PASSWORD": secrets.token_urlsafe(24)}
    service = Service(["sh", str(SCRIPT), str(folder)], folder, environment, log)
    try:
        deadline = time.monotonic() + READY_SECONDS
        while not (log.is_file() and "READY" in log.read_text(encoding="utf-8", errors="replace")):
            if not service.running() or time.monotonic() > deadline:
                message = f"the job's keychain did not start; see {log.name}"
                raise SandboxError(message)
            time.sleep(0.5)
        yield {"DBUS_SESSION_BUS_ADDRESS": f"unix:path={folder / 'bus'}"}
    finally:
        service.stop()
