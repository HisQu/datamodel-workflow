"""A fake `git` whose child outlives it unless its whole process group is killed, and the
FIFO that tells whether that child is gone, waiting for events, never by sleeping. POSIX
only; the tests that use it run on Linux."""

from __future__ import annotations

import os
import select
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


def fake_git_with_a_child(directory: Path, child_output: Path, *, first: str = "") -> Path:
    """A `git` that runs the shell line `first`, then starts a child that writes `started` to
    `child_output` and sleeps on holding it open, and waits for that child; `update-ref`
    reads its input and succeeds."""
    fake_git = directory / "fake-git"
    fake_git.write_text(
        '#!/bin/sh\ncase "$*" in *update-ref*) cat >/dev/null; exit 0;; esac\n'
        f"{first}\n"
        f'{{ printf started; exec sleep 60; }} > "{child_output}" &\nwait\n',
        encoding="utf-8",
    )
    fake_git.chmod(0o755)
    return fake_git


def fifo_reader(path: Path) -> int:
    """A FIFO at `path`, opened for reading without waiting for its writer."""
    if sys.platform != "win32":
        os.mkfifo(path)
        return os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    else:  # noqa: RET505 - spelled out, mypy checks each platform's branch without "unreachable"
        raise NotImplementedError


def writer_gone_within(reader: int, seconds: float) -> bool:
    """Whether the child wrote `started` and then closed its end within `seconds`: the end of
    the FIFO comes when its last writer is gone."""
    received = b""
    while True:
        readable, _, _ = select.select([reader], [], [], seconds)
        if not readable:
            return False
        chunk = os.read(reader, 64)
        if not chunk:
            return received == b"started"
        received += chunk
