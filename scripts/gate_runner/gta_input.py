# ruff: noqa: T201
"""The pinned GTA for fleet hosts without GitHub access, carried in the commit a job checks out.

GTA is a private repository the connector's tests install over SSH. A fleet host need not read
it. A gate whose lanes need GTA checks out a carrier of the commit it gates, carrying the GTA
commit it pins (`carrier`, checkout_commit.py), so the fleet's push of the checkout brings GTA to
the host's shared repository. This PC fetches the pinned commit into a cached mirror, and from
there its objects into the gate's own repository, objects only. On the host, `GIT_SSH_COMMAND`
(which the connector passes to uv for Git-pinned installs) answers only for GTA's repository,
from the shared repository. The pin stays where it
is: the connector configuration's default (`local_setup.gta_requirement`)."""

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

from . import checkout_commit
from .common import GateError, capture, tool

# This PC's mirror of the pinned commits, beside the gate's other fleet caches.
MIRROR: Final = Path("~/fleet/cache/dmw-gate/gta.git")
SCHEMA_PATH: Final = CONNECTOR_CONFIGURATION_SCHEMA.relative_to(REPOSITORY_ROOT).as_posix()


def pinned_requirement(revision: str, repository: Path) -> str:
    """The GTA requirement, repository and commit, that `revision` pins in `repository`, never
    the checkout's (Sol r1, 31 Oct 2026: a builder's checkout and the commit it gates may pin
    different ones). An empty schema at that commit is refused, never read as "no text" (Sol r3:
    gta_requirement would then take this checkout's file)."""
    shown = capture([tool("git"), "show", f"{revision}:{SCHEMA_PATH}"], cwd=repository)
    if shown.returncode != 0 or not shown.stdout.strip():
        message = f"{revision[:9]} has no {SCHEMA_PATH} to read the pinned GTA from"
        raise GateError(message)
    return gta_requirement(shown.stdout)


def carrier(repository: Path, revision: str) -> str:
    """The commit a job checks out to gate `revision` with the GTA it pins, fetched from the
    repository the same pin names (Sol r2, 31 Oct 2026): `revision`'s tree, carrying that GTA
    commit (checkout_commit.carrier), its objects taken from this PC's mirror."""
    requirement = pinned_requirement(revision, repository)
    commit = requirement.rsplit("@", 1)[1]
    checkout_commit.borrowed(repository, mirrored(commit, gta_repository(requirement)), commit)
    return checkout_commit.carrier(repository, revision, [commit])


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


def serve_from_checkout(checkout: Path, job_folder: Path, revision: str) -> None:
    """Inside the job: answer git's SSH requests for GTA with the commit `revision` pins alone,
    from a checkout that holds `revision`'s tree (checkout_commit.identity, which the log names).

    uv can't ask GitHub whether the pin names a commit (the repository is private), so it
    fetches every branch and HEAD. The fleet's shared repository has no HEAD and holds other
    projects' branches, so the job serves a repository of its own: one branch at the pinned
    commit, its objects borrowed from the shared repository, nothing copied."""
    git, requirement = tool("git"), pinned_requirement(revision, checkout)
    commit = requirement.rsplit("@", 1)[1]
    print(checkout_commit.identity(checkout, revision, [commit]), flush=True)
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
    path = gta_repository(requirement).split(":", 1)[1]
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
    print(f"GTA {commit[:9]}, which {revision[:9]} pins, served from {shared}.", flush=True)
