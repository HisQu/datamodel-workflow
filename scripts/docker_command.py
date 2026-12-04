"""A Docker command within a deadline: past it, the command and every process it started are
killed, and DockerUnanswered names it. A Docker that stops answering otherwise holds its caller
for good: a rehearsal's teardown, which no stop interrupts, ran past its step's deadline until
it was cancelled (dmw-rehearse-rg-move-3-5899, 30 Nov). The words and the exit code are the
fleet's own for its container check ("Docker didn't answer within its check", exit 125), so a
job ends the same way whichever of the two saw it. The scripts' one owner of a Docker command,
the gate's included (`docker-command` in check_one_owner.py). Standard library only:
mongo_search and the deploy scripts use it too.
"""

from __future__ import annotations

import codecs
import io
import subprocess
from typing import TYPE_CHECKING, Final

from process_tree import ProcessTree

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from process_tree import Stream

UTF8: Final = codecs.getincrementaldecoder("utf-8")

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
    (a log, or a dump's binary archive) or None for the caller's terminal goes as given. Past
    `seconds`, or on any exception while it runs (a step's stop), it is killed with every
    process it started (process_tree.py), `docker compose`, a plugin process of `docker`, too."""
    tree = ProcessTree(argv, cwd, env, stdin=stdin, stdout=stdout, stderr=stderr)
    try:
        output, errors = tree.communicate(seconds)
    except subprocess.TimeoutExpired:
        raise DockerUnanswered(seconds, argv) from None
    return subprocess.CompletedProcess(
        list(argv), tree.process.returncode, _text(output), _text(errors)
    )


def follow_docker(argv: Sequence[str]) -> ProcessTree:
    """A long-running Docker command (`docker events`, a status loop in a container) whose
    output its caller reads as it comes, from `.process.stdout` in bytes; no deadline, so the
    caller stops it, with all it started, by `.stop()`. Its errors go nowhere."""
    return ProcessTree(argv, stderr=subprocess.DEVNULL)


def _text(data: bytes) -> str:
    """Output as subprocess's text mode reads it: UTF-8, unreadable bytes replaced, newlines
    as \\n."""
    return io.IncrementalNewlineDecoder(UTF8(errors="replace"), translate=True).decode(
        data, final=True
    )
