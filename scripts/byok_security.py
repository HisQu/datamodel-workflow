"""Local file protections shared by the BYOK setup scripts."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path


def protect_local_secret(path: Path) -> None:
    """Restrict a secret file to the current local user."""
    if os.name == "nt":
        identity = subprocess.run(
            ["whoami"], check=True, text=True, capture_output=True
        ).stdout.strip()
        subprocess.run(
            ["icacls", str(path), "/inheritance:r", "/grant:r", f"{identity}:(R,W)"],
            check=True,
            text=True,
            capture_output=True,
        )
    else:
        path.chmod(0o600)
