"""Git as seeding runs it: a subprocess with a deadline, without the user's own Git settings,
so what it writes depends on nothing of theirs. The hosted sources a seed carries
(hosted_sources.py) and the history `dmw-seed-history --from-git` reads (history_command.py)
run it here."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from typing import TYPE_CHECKING, Final

from dmw.seeding.failures import SeedingFailedError

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

GIT_TIMEOUT_SECONDS: Final = 120.0


def run_git(
    *arguments: str,
    directory: Path | None = None,
    environment: Mapping[str, str] | None = None,
    standard_input: bytes | None = None,
) -> bytes:
    """Git's standard output; `SeedingFailedError` if Git is missing, fails or takes longer
    than `GIT_TIMEOUT_SECONDS`. A message names no credentials of a remote URL."""
    executable = shutil.which("git")
    if executable is None:
        message = f"Git is not on PATH; git {arguments[0]} needs it."
        raise SeedingFailedError(message)
    command = [executable, *(("-C", str(directory)) if directory is not None else ()), *arguments]
    try:
        completed = subprocess.run(  # noqa: S603 - Git, with arguments seeding builds
            command,
            input=standard_input,
            capture_output=True,
            timeout=GIT_TIMEOUT_SECONDS,
            check=False,
            env={
                **os.environ,
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_TERMINAL_PROMPT": "0",
                **(environment or {}),
            },
        )
    except subprocess.TimeoutExpired as error:
        message = f"git {arguments[0]} took longer than {GIT_TIMEOUT_SECONDS:.0f} s."
        raise SeedingFailedError(message) from error
    if completed.returncode != 0:
        shown = " ".join(re.sub(r"//[^/@]*@", "//", argument) for argument in arguments[:2])
        stderr = completed.stderr.decode(errors="replace").strip()
        message = f"git {shown} failed: {stderr}"
        raise SeedingFailedError(message)
    return completed.stdout
