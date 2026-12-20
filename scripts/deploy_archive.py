"""The deploy archive: a DMW commit with the pinned GTA and NRESE its server image installs.

`git archive` of the commit under `dmw/`, and the GTA that commit pins under `dmw/server/gta/`,
where server/Dockerfile installs it, with the requirement it is in `.dmw-requirement`
(dmw.threads.server_keys.installed_gta). The deploy host needs no GitHub access: the GTA commit
comes from this PC's mirror, fetched if missing, as the gate's fleet jobs get it
(gate_runner/gta_input.py). Nothing of GTA is committed to DMW.

NRESE's build of the pin the commit's versions.toml names goes under `dmw/server/nrese/`, from
this PC's store of builds (`just nrese-artefact`), each part read once and checked, when the
commit's server image installs it (its server/Dockerfile reads `NRESE_CONTEXT`; an older commit's
image installs none, so its archive, a rollback's, carries none). Without the build, or with one
of another pin or a changed binary, the archive is refused and the message names the command
that builds that commit's pin.

It also names its commit in `dmw/server/build.json`, which the server image carries to the help
menu (dmw.api.routes.server_build, F160): the deployed server says which commit it runs."""

from __future__ import annotations

import argparse
import gzip
import io
import json
import os
import subprocess
import sys
import tarfile
import tomllib
from typing import TYPE_CHECKING, Final

from gate_runner.common import GateError, tool
from gate_runner.gta_input import mirrored
from local_setup import REPOSITORY_ROOT
from nrese_artefact import ARTEFACTS, BINARY, verified
from pinned_versions import parse

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

PREFIX: Final = "dmw/"
GTA_FOLDER: Final = "server/gta/"
"""In the server image's build context; ignored by git."""
NRESE_FOLDER: Final = "server/nrese/"
"""NRESE's build in the server image's build context; ignored by git."""
NRESE_CONTEXT: Final = "/context/nrese"
"""What a server/Dockerfile that installs NRESE's build reads."""
SERVER_DEFAULTS: Final = "server/src/dmw/kernel/configuration_defaults.toml"
"""Where a commit pins its server's GTA, as the image's build reads it."""
REQUIREMENT_FILE: Final = ".dmw-requirement"
BUILD_FILE: Final = "server/build.json"
"""The commit the archive carries, in the server image's build context; ignored by git."""
UNCONFIGURED: Final = (
    *("-c", "core.autocrlf=false", "-c", "core.eol=lf", "-c", "tar.umask=0002"),
    *("-c", f"core.attributesFile={os.devnull}"),
)
"""No setting of the packing machine's Git changes the archive's bytes: no line-ending
conversion (this PC's Git sets autocrlf), git's own mode mask, no machine-wide attributes
(GIT_ATTR_NOSYSTEM too). The commits' own .gitattributes still apply; neither DMW's nor GTA's
names a filter, ident, encoding or export- attribute, whose effects no setting here undoes."""


def gta_requirement(commit: str) -> str:
    """The GTA `commit` pins: its server's `gta_requirement`."""
    shown = _git(REPOSITORY_ROOT, "show", f"{commit}:{SERVER_DEFAULTS}")
    requirement: str = tomllib.loads(shown.decode())["threads"]["server_keys"]["gta_requirement"]
    return requirement


def write_archive(commit: str, output: Path) -> None:
    requirement = gta_requirement(commit)
    nrese = _nrese_entries(commit)  # refused before anything is written
    gta_commit = requirement.rsplit("@", 1)[1]
    parts = (
        (REPOSITORY_ROOT, commit, PREFIX),
        (mirrored(gta_commit), gta_commit, PREFIX + GTA_FOLDER),
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    # The same bytes on any host and day: gzip records no time and no name, git archive the
    # commit's time, and the entries written here none.
    with (
        output.open("wb") as raw,
        gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as packed,
        tarfile.open(fileobj=packed, mode="w") as archive,
    ):
        for repository, revision, prefix in parts:
            tree = _git(repository, "archive", "--format=tar", f"--prefix={prefix}", revision)
            with tarfile.open(fileobj=io.BytesIO(tree)) as members:
                for member in members:
                    content = members.extractfile(member) if member.isfile() else None
                    archive.addfile(member, content)
        for name, data in (
            (GTA_FOLDER + REQUIREMENT_FILE, f"{requirement}\n".encode()),
            (BUILD_FILE, f"{json.dumps({'commit': commit})}\n".encode()),  # noqa: TID251
            *nrese,
        ):
            record = tarfile.TarInfo(PREFIX + name)
            # This PC's files carry no exec bit: the archive gives NRESE's binary its own.
            record.size, record.mode = len(data), 0o755 if name.endswith(BINARY) else 0o644
            archive.addfile(record, io.BytesIO(data))


def _nrese_entries(commit: str) -> list[tuple[str, bytes]]:
    """The verified build of `commit`'s NRESE pin as archive entries; none where its server
    image installs none."""
    if NRESE_CONTEXT not in _git(REPOSITORY_ROOT, "show", f"{commit}:server/Dockerfile").decode():
        return []
    pins = parse(_git(REPOSITORY_ROOT, "show", f"{commit}:versions.toml").decode())
    pin, recorded = pins.built_images["nrese"], pins.built_digests.get("nrese")
    if recorded is None:
        message = (
            f"versions.toml at {commit[:12]} records no sha256 beside NRESE's pin {pin[:7]}: "
            f"run `just nrese-artefact {commit[:12]}` and record the one it prints."
        )
        raise GateError(message)
    parts = verified(ARTEFACTS.expanduser() / pin, pin, recorded, of=commit[:12])
    return [(NRESE_FOLDER + name, content) for name, content in parts.items()]


def _git(repository: Path, *arguments: str) -> bytes:
    done = subprocess.run(  # noqa: S603 - git on our own repositories
        [tool("git"), *UNCONFIGURED, "-C", str(repository), *arguments],
        capture_output=True,
        check=False,
        env={**os.environ, "GIT_ATTR_NOSYSTEM": "1"},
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
