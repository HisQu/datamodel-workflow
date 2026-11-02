# ruff: noqa: T201
"""No test, script or walk names the production server (F144, Johannes, 2 Nov 2026: "the autoamted
sandbox tests need to make sure they don't actuallyconnect to the productio ndatabase or clutter
anything. i would like that neforced please").

Every tracked file is read, in any case, as are the server's subdomains, except the files
scripts/production_host.toml allows, each with its reason: documentation, project data, and the
list itself. A deploy recipe takes the server as an argument, so no code needs its name. What
keeps tests and walks on this PC at run time is their own guard (tests/mongo_databases.py, the
loaders' transport, frontend/scripts/disposableTarget.mjs); this check keeps the name out of
what they could be pointed at. Run from the repository root (`just check-production-host`);
`--root` checks another tree. Standard library only.
"""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

from tracked_files import tracked_files

POLICY_FILE: Final = Path(__file__).with_name("production_host.toml")


@dataclass(frozen=True, slots=True)
class Policy:
    """The production server's names, and the path patterns whose files may name it."""

    hosts: tuple[str, ...]
    allowed: tuple[str, ...]

    @classmethod
    def load(cls, path: Path) -> Policy:
        table = tomllib.loads(path.read_text(encoding="utf-8"))
        hosts, allowed = table.get("hosts"), table.get("allowed", {})
        if not hosts or not all(isinstance(host, str) and host for host in hosts):
            message = f"{path}: `hosts` lists no name of the production server"
            raise ValueError(message)
        if not all(isinstance(reason, str) and reason for reason in allowed.values()):
            message = f"{path}: every allowed path pattern says why"
            raise ValueError(message)
        return cls(hosts=tuple(hosts), allowed=tuple(allowed))

    def names(self) -> re.Pattern[str]:
        """A host as a whole name or a domain under it: not a longer name that ends alike."""
        hosts = "|".join(re.escape(host) for host in self.hosts)
        return re.compile(rf"(?<![\w-])(?:{hosts})(?![\w-])", re.IGNORECASE)

    def allows(self, relative: str) -> bool:
        return any(PurePosixPath(relative).full_match(pattern) for pattern in self.allowed)


def findings(root: Path, policy: Policy) -> list[str]:
    """One line per tracked file the policy doesn't allow that names the server, with its lines."""
    names = policy.names()
    found = []
    for relative in tracked_files(root):
        if policy.allows(relative):
            continue
        try:
            text = (root / relative).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # Binary, or deleted in the working tree.
        lines = [str(at) for at, line in enumerate(text.splitlines(), 1) if names.search(line)]
        if lines:
            found.append(
                f"{relative}:{','.join(lines)}: names the production server. Tests, scripts and "
                "walks run against a DMW on this PC; a deploy recipe takes the server as an "
                "argument (F144, scripts/production_host.toml)."
            )
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    arguments = parser.parse_args(argv)
    found = findings(arguments.root, Policy.load(POLICY_FILE))
    for line in found:
        print(line, file=sys.stderr)
    if not found:
        print("Production server: no test, script or walk names it.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
