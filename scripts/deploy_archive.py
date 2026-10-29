"""The deploy archive: a DMW commit with the pinned GTA its server image installs.

`git archive` of the commit under `dmw/`, and the pinned GTA's tree under `dmw/server/gta/`,
where server/Dockerfile installs it. The deploy host needs no GitHub access: the GTA commit
comes from this PC's mirror of the pin, fetched if missing, as the gate's fleet jobs get it
(gate_runner/gta_input.py). Nothing of GTA is committed to DMW."""

from __future__ import annotations

import argparse
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

from gate_runner.common import GateError, tool
from gate_runner.gta_input import mirrored_pin
from local_setup import REPOSITORY_ROOT

if TYPE_CHECKING:
    from collections.abc import Sequence

PREFIX: Final = "dmw/"
GTA_FOLDER: Final = "server/gta/"
"""In the server image's build context; ignored by git."""


def write_archive(commit: str, output: Path) -> None:
    git = tool("git")
    gta_mirror, gta_commit = mirrored_pin()
    parts = ((REPOSITORY_ROOT, commit, PREFIX), (gta_mirror, gta_commit, PREFIX + GTA_FOLDER))
    with tarfile.open(output, "w:gz") as archive:
        for repository, revision, prefix in parts:
            command = [git, "-C", str(repository), "archive", "--format=tar", f"--prefix={prefix}"]
            with subprocess.Popen([*command, revision], stdout=subprocess.PIPE) as tree:
                assert tree.stdout is not None  # noqa: S101 - opened with a pipe
                with tarfile.open(fileobj=tree.stdout, mode="r|") as members:
                    for member in members:
                        archive.addfile(member, members.extractfile(member))
            if tree.returncode:
                message = f"git archive {revision} failed in {repository}"
                raise GateError(message)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("commit", nargs="?", default="HEAD")
    arguments = parser.parse_args(argv)
    git = [tool("git"), "-C", str(REPOSITORY_ROOT), "rev-parse"]
    commit = subprocess.run(
        [*git, "--verify", f"{arguments.commit}^{{commit}}"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    output = REPOSITORY_ROOT / ".local" / f"dmw-{commit[:12]}.tar.gz"
    try:
        write_archive(commit, output)
    except GateError as error:
        output.unlink(missing_ok=True)
        print(error, file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
