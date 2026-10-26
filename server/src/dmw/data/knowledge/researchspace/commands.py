"""Running one command of a ResearchSpace adapter, bounded in time (K-13). Its output is
the tool's or Docker's own; neither holds secrets (the tool's install token is fixed and
fictional, `tools/researchspace-config/dmw_researchspace/install.py`)."""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

_DETAIL_CHARACTERS: Final = 2000


@dataclass(frozen=True, slots=True)
class CommandResult:
    exit_code: int
    stdout: str
    stderr: str

    @property
    def last_lines(self) -> str:
        """The end of what the command said on error, for a problem's detail."""
        return (self.stderr.strip() or self.stdout.strip())[-_DETAIL_CHARACTERS:]


async def run_command(command: Sequence[str], *, step: str, timeout_seconds: int) -> CommandResult:
    """Run `command`; `researchspace_unavailable` naming `step` if it cannot be started or
    runs out of time (it is killed then)."""
    try:
        process = await asyncio.create_subprocess_exec(
            *command,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except OSError as error:
        raise DmwError(
            ErrorCode.RESEARCHSPACE_UNAVAILABLE,
            f"The ResearchSpace step '{step}' could not start '{command[0]}'.",
            details={"step": step, "reason": type(error).__name__},
        ) from error
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout_seconds)
    except TimeoutError as error:
        with contextlib.suppress(ProcessLookupError):
            process.kill()
        await process.wait()
        raise DmwError(
            ErrorCode.RESEARCHSPACE_UNAVAILABLE,
            f"The ResearchSpace step '{step}' took longer than {timeout_seconds} s.",
            details={"step": step, "setting": "data.researchspace.timeout_seconds"},
        ) from error
    return CommandResult(
        exit_code=process.returncode if process.returncode is not None else -1,
        stdout=stdout.decode("utf-8", errors="replace"),
        stderr=stderr.decode("utf-8", errors="replace"),
    )
