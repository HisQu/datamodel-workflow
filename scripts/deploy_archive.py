"""The deploy archive: a DMW commit with the pinned GTA its server image installs.

`git archive` of the commit under `dmw/`, and the GTA that commit pins under `dmw/server/gta/`,
where server/Dockerfile installs it, with the requirement it is in `.dmw-requirement`
(dmw.threads.server_keys.installed_gta). The deploy host needs no GitHub access: the GTA commit
comes from this PC's mirror, fetched if missing, as the gate's fleet jobs get it
(gate_runner/gta_input.py). Nothing of GTA is committed to DMW.

It also names its commit in `dmw/server/build.json`, which the server image carries to the help
menu (dmw.api.routes.server_build, F160): the deployed server says which commit it runs."""

from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
import tarfile
import tomllib
from typing import TYPE_CHECKING, Final

from gate_runner.common import GateError, tool
from gate_runner.gta_input import mirrored
from local_setup import REPOSITORY_ROOT

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

PREFIX: Final = "dmw/"
GTA_FOLDER: Final = "server/gta/"
"""In the server image's build context; ignored by git."""
SERVER_DEFAULTS: Final = "server/src/dmw/kernel/configuration_defaults.toml"
"""Where a commit pins its server's GTA, as the image's build reads it."""
REQUIREMENT_FILE: Final = ".dmw-requirement"
BUILD_FILE: Final = "server/build.json"
"""The commit the archive carries, in the server image's build context; ignored by git."""


def gta_requirement(commit: str) -> str:
    """The GTA `commit` pins: its server's `gta_requirement`."""
    shown = _git(REPOSITORY_ROOT, "show", f"{commit}:{SERVER_DEFAULTS}")
    requirement: str = tomllib.loads(shown.decode())["threads"]["server_keys"]["gta_requirement"]
    return requirement


def write_archive(commit: str, output: Path) -> None:
    requirement = gta_requirement(commit)
    gta_commit = requirement.rsplit("@", 1)[1]
    parts = (
        (REPOSITORY_ROOT, commit, PREFIX),
        (mirrored(gta_commit), gta_commit, PREFIX + GTA_FOLDER),
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(output, "w:gz") as archive:
        for repository, revision, prefix in parts:
            tree = _git(repository, "archive", "--format=tar", f"--prefix={prefix}", revision)
            with tarfile.open(fileobj=io.BytesIO(tree)) as members:
                for member in members:
                    content = members.extractfile(member) if member.isfile() else None
                    archive.addfile(member, content)
        for name, text in (
            (GTA_FOLDER + REQUIREMENT_FILE, f"{requirement}\n"),
            (BUILD_FILE, f"{json.dumps({'commit': commit})}\n"),  # noqa: TID251 - bare Python
        ):
            recorded = text.encode()
            record = tarfile.TarInfo(PREFIX + name)
            record.size, record.mode = len(recorded), 0o644
            archive.addfile(record, io.BytesIO(recorded))


def _git(repository: Path, *arguments: str) -> bytes:
    done = subprocess.run(  # noqa: S603 - git on our own repositories
        [tool("git"), "-C", str(repository), *arguments], capture_output=True, check=False
    )
    if done.returncode:
        message = f"git {arguments[0]} failed in {repository}: {done.stderr.decode().strip()}"
        raise GateError(message)
    return done.stdout


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("commit", nargs="?", default="HEAD")
    arguments = parser.parse_args(argv)
    try:
        resolved = _git(REPOSITORY_ROOT, "rev-parse", "--verify", f"{arguments.commit}^{{commit}}")
        commit = resolved.decode().strip()
        output = REPOSITORY_ROOT / ".local" / f"dmw-{commit[:12]}.tar.gz"
        partial = output.with_name(f"{output.name}.partial")
        try:
            write_archive(commit, partial)
            partial.replace(output)
        finally:
            partial.unlink(missing_ok=True)
    except GateError as error:
        print(error, file=sys.stderr)  # noqa: T201 - a command's answer
        return 1
    print(output)  # noqa: T201 - a command's answer
    return 0


if __name__ == "__main__":
    sys.exit(main())
