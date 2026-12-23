"""The deploy record: which commit runs on live before a given commit, the previous release.

Each deploy to live records itself as an annotated tag `deployed/<UTC time>` at the commit it
deployed (`python scripts/deployed_release.py tag <commit>`, pushed by the person who deploys).
A tag is never moved; the next deploy adds one. The previous release of a commit is the newest
such tag that commit reaches. The gate resolves it here, where the tags are, and passes its
commit to the upgrade tests as DMW_TEST_PREVIOUS_RELEASE (gate_runner/fleet_set.py for fleet
lanes, gate_runner/containers.py for a gate on this PC; server/tests/api/previous_release.py
reads it), because a lane's snapshot and a fleet host's repository hold no tags. A DMW_TEST_
name, as the settings loader leaves those to the tests and the tests' own environment keeps
them. Standard library only."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from gate_runner.common import GateError, capture, tool

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

VARIABLE: Final = "DMW_TEST_PREVIOUS_RELEASE"
PREFIX: Final = "deployed/"
TIME_FORMAT: Final = "%Y%m%dT%H%M%SZ"
"""UTC in ISO 8601's basic form: git refuses ':' in a ref, and names in it sort by time."""
TAG: Final = re.compile(r"deployed/\d{8}T\d{6}Z")
GIT_SECONDS: Final = 60
"""Listing a repository's tags takes well under a second."""


@dataclass(frozen=True, slots=True)
class Deployed:
    """One deploy record: its tag and the commit it names."""

    tag: str
    commit: str


def tag_name(at: datetime) -> str:
    return PREFIX + at.astimezone(UTC).strftime(TIME_FORMAT)


def previous_release(repository: Path, commit: str) -> Deployed | None:
    """The newest deploy record `commit` reaches in `repository`; None when it reaches none."""
    listed = _git(repository, "tag", "--merged", commit, "--list", f"{PREFIX}*")
    names = sorted(name for name in listed.split() if TAG.fullmatch(name))
    if not names:
        return None
    return Deployed(names[-1], _git(repository, "rev-parse", f"{names[-1]}^{{commit}}").strip())


def environment(repository: Path, commit: str) -> dict[str, str]:
    """VARIABLE for a test run of `commit`, naming its previous release; empty without one, or
    where git can't say, so the upgrade tests that need it fail closed and say why, and no other
    lane fails for it."""
    try:
        found = previous_release(repository, commit)
    except GateError:
        return {}
    return {} if found is None else {VARIABLE: found.commit}


def record(repository: Path, commit: str, at: datetime) -> str:
    """A deploy of `commit` at `at`, recorded as its annotated tag in `repository`; its name."""
    full = _git(repository, "rev-parse", "--verify", f"{commit}^{{commit}}").strip()
    name = tag_name(at)
    _git(repository, "tag", "--annotate", name, full, "--message", f"Deployed {full}")
    return name


def _git(repository: Path, *arguments: str) -> str:
    try:
        answer = capture([tool("git"), *arguments], cwd=repository, timeout=GIT_SECONDS)
    except (OSError, subprocess.TimeoutExpired) as error:
        message = f"git {' '.join(arguments)} failed: {error}"
        raise GateError(message) from error
    if answer.returncode != 0:
        message = f"git {' '.join(arguments)} failed: {answer.stderr.strip()}"
        raise GateError(message)
    return answer.stdout


def _moment(text: str) -> datetime:
    """A time the command line names, refused without its zone: a tag's time is UTC."""
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        message = f"{text!r} names no zone; write it as 2026-12-20T11:06:00Z"
        raise argparse.ArgumentTypeError(message)
    return moment


def main(argv: Sequence[str] | None = None) -> int:
    from pathlib import Path  # noqa: PLC0415 - only the command line needs it at run time

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    newest = commands.add_parser("newest", help="print the previous release of COMMIT")
    newest.add_argument("commit", nargs="?", default="HEAD")
    tag = commands.add_parser("tag", help="record a deploy of COMMIT as its tag, here")
    tag.add_argument("commit")
    tag.add_argument("--at", type=_moment, help="its time with its zone (default: now)")
    arguments = parser.parse_args(argv)
    repository = Path(__file__).resolve().parent.parent
    try:
        if arguments.command == "newest":
            found = previous_release(repository, arguments.commit)
            answer = found.commit if found else ""
        else:
            name = record(repository, arguments.commit, arguments.at or datetime.now(UTC))
            answer = f"Tagged {arguments.commit} as {name}. Publish it: git push origin {name}"
    except GateError as error:
        print(error, file=sys.stderr)  # noqa: T201
        return 1
    if not answer:
        missing = f"No {PREFIX} tag is reachable from {arguments.commit}."
        print(missing, file=sys.stderr)  # noqa: T201
        return 1
    print(answer)  # noqa: T201 - the command's answer
    return 0


if __name__ == "__main__":
    sys.exit(main())
