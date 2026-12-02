"""A Docker command within a deadline: past it, the command and every process it started are
killed, and DockerUnanswered names it. A Docker that stops answering otherwise holds its caller
for good: a rehearsal's teardown, which no stop interrupts, ran past its step's deadline until
it was cancelled (dmw-rehearse-rg-move-3-5899, 30 Nov). The words and the exit code are the
fleet's own for its container check ("Docker didn't answer within its check", exit 125), so a
job ends the same way whichever of the two saw it. Standard library only: mongo_search and the
deploy scripts use it too.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
from typing import IO, TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

type Stream = IO[str] | IO[bytes] | int | None
"""A stream as subprocess takes it: a file, PIPE, DEVNULL, STDOUT, or None for the caller's own."""

COMMAND_SECONDS: Final = 120
"""A command's deadline unless its caller gives another: listing, inspecting, removing, a log or
a copy. Under load these take seconds (the fleet's own check allows 5 s for `docker ps`)."""
START_SECONDS: Final = 600
"""The deadline of a command that may pull its image before it starts a container (`docker
run`, `docker compose up`): nothing pulls the pinned images ahead, so a host without one (a new
host, a pin bumped) pulls it inline. No pull was measured on the fleet; this is a stated bound:
the larger pinned image, mongo at 385 MB compressed (Docker Hub, 1 Dec 2026), at about 5 Mbit/s
with its extraction. A caller that also builds, or waits for health, gives its own longer one."""
UNANSWERED_EXIT: Final = 125
"""A job step's exit code when Docker didn't answer, as the fleet's container check ends one."""


class DockerUnanswered(Exception):  # noqa: N818 - named as the fleet says it
    """A Docker command, or a script that drives one, didn't end within its deadline."""

    def __init__(self, seconds: float, argv: Sequence[str]) -> None:
        self.seconds = seconds
        command = " ".join(argv[:6]) + (" ..." if len(argv) > 6 else "")
        super().__init__(f"Docker didn't answer within {seconds:g} s: {command}")


def run_docker(
    argv: Sequence[str],
    *,
    seconds: float = COMMAND_SECONDS,
    stdin: Stream = subprocess.DEVNULL,
    stdout: Stream = subprocess.PIPE,
    stderr: Stream = subprocess.PIPE,
    cwd: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run `argv` within `seconds`; its outcome, whatever its exit code. The streams are
    subprocess's own: by default nothing goes in and both outputs are captured as text; a file
    (a log, or a dump's binary archive) or None for the caller's terminal goes as given. It
    leads a process group of its own on POSIX, so `docker compose`, a plugin process of
    `docker`, goes with it. Any exception while it runs (a step's stop) kills it too, as
    subprocess.run does."""
    options: dict[str, object] = {"stdin": stdin, "stdout": stdout, "stderr": stderr}
    if sys.platform != "win32":
        options["start_new_session"] = True
    with subprocess.Popen(  # noqa: S603 - argv built by the caller, no shell
        list(argv),
        cwd=cwd,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=None if env is None else dict(env),
        **options,  # type: ignore[call-overload]
    ) as process:
        try:
            output, errors = process.communicate(timeout=seconds)
        except subprocess.TimeoutExpired:
            _kill(process)
            raise DockerUnanswered(seconds, argv) from None
        except BaseException:
            _kill(process)
            raise
    return subprocess.CompletedProcess(list(argv), process.returncode, output or "", errors or "")


def _kill(process: subprocess.Popen[str]) -> None:
    """The command and its group gone, then reaped; a pipe a survivor holds is closed unread."""
    try:
        if sys.platform == "win32":
            process.kill()
        else:
            os.killpg(process.pid, signal.SIGKILL)
    except OSError:
        pass
    process.wait()
