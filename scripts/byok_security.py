"""Local file protections shared by the BYOK setup scripts."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path


def _restrict_windows_acl(path: Path) -> None:
    identity = subprocess.run(
        ["whoami"], check=True, text=True, capture_output=True
    ).stdout.strip()
    subprocess.run(
        ["icacls", str(path), "/inheritance:r", "/grant:r", f"{identity}:(R,W)"],
        check=True,
        text=True,
        capture_output=True,
    )


def protect_secret_directory(path: Path) -> None:
    """Allow only the current host user to enter the local secrets directory.

    Other host users therefore cannot reach the files inside, even if a file
    itself must stay world-readable for a container user (see below).
    """
    path.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        path.chmod(0o700)


def protect_local_secret(path: Path, *, container_readable: bool = False) -> None:
    """Restrict a secret file on the host.

    Files bind-mounted as Docker Compose secrets keep their host owner and mode.
    The containers run as different users (backend: 1000, Vault: vault), so an
    owner-only mode (600) makes them unreadable whenever the host user has a
    different UID. Those files are therefore 644 inside a 700 directory; host-only
    files such as the Vault unseal key stay 600.
    """
    if os.name == "nt":
        _restrict_windows_acl(path)
    else:
        path.chmod(0o644 if container_readable else 0o600)
