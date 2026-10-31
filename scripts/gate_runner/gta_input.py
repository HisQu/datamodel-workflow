"""The pinned GTA for fleet hosts without GitHub access, shipped like DMW's own commit.

GTA is a private repository the connector's tests install over SSH. A fleet host need not read
it: this PC fetches the pinned commit into a cached mirror and the job takes it as a second git
input. The fleet stages that commit into the host's shared repository, the one the job's
checkout is a worktree of. On the host, `GIT_SSH_COMMAND` (which the connector passes to uv for
Git-pinned installs) answers only for GTA's repository. The pin stays where it is: the
connector configuration's default (`local_setup.gta_requirement`)."""

from __future__ import annotations

import os
import shlex
from pathlib import Path
from typing import Final

from local_setup import (
    CONNECTOR_CONFIGURATION_SCHEMA,
    REPOSITORY_ROOT,
    gta_repository,
    gta_requirement,
)

from .common import ROOT, GateError, capture, tool

# This PC's mirror of the pinned commits, beside the gate's other fleet caches.
MIRROR: Final = Path("~/fleet/cache/dmw-gate/gta.git")
INPUT_NAME: Final = "gta"
SCHEMA_PATH: Final = CONNECTOR_CONFIGURATION_SCHEMA.relative_to(REPOSITORY_ROOT).as_posix()


def pinned_commit(revision: str | None = None) -> str:
    """The GTA commit the checkout here pins, or the one `revision` pins (Sol r1, 31 Oct 2026:
    a builder's checkout and the commit it gates may pin different ones)."""
    requirement = gta_requirement() if revision is None else pinned_requirement(revision)
    return requirement.rsplit("@", 1)[1]


def pinned_requirement(revision: str) -> str:
    """The GTA requirement, repository and commit, that `revision` pins. An empty schema at
    that commit is refused, never read as "no text" (Sol r3: gta_requirement would then take
    this checkout's file)."""
    shown = capture([tool("git"), "show", f"{revision}:{SCHEMA_PATH}"], cwd=ROOT)
    if shown.returncode != 0 or not shown.stdout.strip():
        message = f"{revision[:9]} has no {SCHEMA_PATH} to read the pinned GTA from"
        raise GateError(message)
    return gta_requirement(shown.stdout)


def fleet_input(revision: str) -> dict[str, object]:
    """The job input holding the GTA commit that `revision`, the commit the job gates, pins,
    fetched from the repository that same pin names (Sol r2, 31 Oct 2026)."""
    requirement = pinned_requirement(revision)
    commit = requirement.rsplit("@", 1)[1]
    mirror = mirrored(commit, gta_repository(requirement))
    return {"name": INPUT_NAME, "source": {"git": mirror.as_posix(), "rev": commit}}


def mirrored(commit: str, repository: str | None = None) -> Path:
    """This PC's mirror, holding the GTA `commit`, fetched if missing from `repository`, else
    from the one this checkout pins; the deploy archive takes GTA's tree from it too
    (scripts/deploy_archive.py)."""
    git, mirror = tool("git"), MIRROR.expanduser()
    if (
        not (mirror / "HEAD").is_file()
        and capture([git, "init", "--bare", "-q", str(mirror)]).returncode
    ):
        message = f"could not make the GTA mirror {mirror}"
        raise GateError(message)
    if capture([git, "-C", str(mirror), "cat-file", "-e", f"{commit}^{{commit}}"]).returncode:
        source = repository or gta_repository()
        fetched = capture([git, "-C", str(mirror), "fetch", "-q", source, commit])
        if fetched.returncode:
            message = f"could not fetch the pinned GTA {commit}: {fetched.stderr.strip()}"
            raise GateError(message)
    return mirror


def serve_from_checkout(checkout: Path, job_folder: Path) -> None:
    """Inside the job: answer git's SSH requests for GTA with the pinned commit alone.

    uv can't ask GitHub whether the pin names a commit (the repository is private), so it
    fetches every branch and HEAD. The fleet's shared repository has no HEAD and holds other
    projects' branches, so the job serves a repository of its own: one branch at the pinned
    commit, its objects borrowed from the shared repository, nothing copied."""
    git, commit = tool("git"), pinned_commit()
    common = [git, "-C", str(checkout), "rev-parse", "--path-format=absolute", "--git-common-dir"]
    shared = capture(common).stdout.strip()
    served = job_folder / "gta.git"
    capture([git, "init", "--bare", "-q", str(served)])
    # Line ends as git reads them: on Windows, Python would end the path with a carriage return.
    alternates = served / "objects" / "info" / "alternates"
    alternates.write_text(f"{shared}/objects\n", encoding="utf-8", newline="\n")
    pin = [git, "--git-dir", str(served), "update-ref", "refs/heads/pinned", commit]
    if not shared or capture(pin).returncode:
        message = f"the fleet staged no pinned GTA {commit} beside the job's checkout"
        raise GateError(message)
    capture([git, "--git-dir", str(served), "symbolic-ref", "HEAD", "refs/heads/pinned"])
    # git runs `<command> [options] <host> "git-upload-pack '<path>'"`; only GTA's path is served.
    path = gta_repository().split(":", 1)[1]
    requests = f"\"git-upload-pack '{path}'\" | \"git-upload-pack '/{path}'\""
    script = job_folder / "gta-over-ssh.sh"
    script.write_text(
        "#!/bin/sh\n"
        # git's probe for an OpenSSH client: fail it quietly, so git calls this a simple one.
        '[ "$1" = -G ] && exit 1\n'
        "for request; do :; done\n"
        f'case "$request" in {requests}) ;;\n'
        f'  *) echo "only {path} is served in this fleet job" >&2; exit 1 ;; esac\n'
        f"exec git-upload-pack {shlex.quote(served.as_posix())}\n",
        encoding="utf-8",
        newline="\n",
    )
    os.environ["GIT_SSH_COMMAND"] = f"sh {shlex.quote(script.as_posix())}"
