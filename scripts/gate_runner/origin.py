"""The integration commit as origin has it now: the gate fetches origin/v2 before it decides
anything against it. A stale local ref was gated silently, reported only as "Gating HEAD …",
and cost two gate rounds (gate-tool-1219, 19 Dec 2026). The fetch is bounded: past its deadline
git and everything it started are stopped, and the gate fails closed, never against the ref it
had (Lords rule.remote-calls-have-deadlines)."""

from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING, Final

from process_tree import ProcessTree

from . import levels
from .common import GateError, tool

if TYPE_CHECKING:
    from pathlib import Path

REMOTE: Final = "origin"
BRANCH: Final = levels.INTEGRATION_REF.removeprefix(f"{REMOTE}/")
REFSPEC: Final = f"+refs/heads/{BRANCH}:refs/remotes/{levels.INTEGRATION_REF}"
# A fetch of origin/v2 takes seconds here; past this, the network or the remote is the problem.
FETCH_SECONDS: Final = 120


def fetch(repository: Path) -> None:
    """Move the repository's origin/v2 to origin's v2, or refuse with git's own words."""
    argv = [tool("git"), "-C", str(repository), "fetch", "--quiet", "--no-tags", REMOTE, REFSPEC]
    fetching = ProcessTree(argv)
    try:
        output, _ = fetching.communicate(FETCH_SECONDS)
    except subprocess.TimeoutExpired as expired:
        message = (
            f"`git fetch {REMOTE} {BRANCH}` took over {FETCH_SECONDS} s and was stopped: the gate "
            f"decides nothing against a {levels.INTEGRATION_REF} it could not fetch"
        )
        raise GateError(message) from expired
    if fetching.process.returncode != 0:
        said = output.decode("utf-8", "replace").strip() or f"exit {fetching.process.returncode}"
        message = (
            f"`git fetch {REMOTE} {BRANCH}` failed ({said}): the gate decides nothing against a "
            f"{levels.INTEGRATION_REF} it could not fetch"
        )
        raise GateError(message)


def fetched(repository: Path) -> str | None:
    """The integration commit once fetched; None when origin has no such branch."""
    fetch(repository)
    return levels.resolved(repository, levels.INTEGRATION_REF)
