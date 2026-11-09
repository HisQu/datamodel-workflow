# ruff: noqa: T201
"""The pinned GTA for fleet hosts without GitHub access, carried in the commit a job checks out.

GTA is a private repository the connector's tests install over SSH. A fleet host need not read
it. A fleet job takes one git input, its checkout (the fleet's F150), and the fleet stages it by
pushing that commit, with every object it reaches, into the host's shared repository. So a gate
whose lanes need GTA checks out a carrier of the commit it gates (`carrier`): that commit's tree,
with the commit as its first parent and the GTA commit it pins as its second. This PC fetches the
pinned commit into a cached mirror, and from there its objects into the gate's own repository,
objects only. On the host, `GIT_SSH_COMMAND` (which the connector passes to uv for Git-pinned
installs) answers only for GTA's repository, from the shared repository. The pin stays where it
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

from .common import GateError, capture, commit_environment, run, tool

# This PC's mirror of the pinned commits, beside the gate's other fleet caches.
MIRROR: Final = Path("~/fleet/cache/dmw-gate/gta.git")
SCHEMA_PATH: Final = CONNECTOR_CONFIGURATION_SCHEMA.relative_to(REPOSITORY_ROOT).as_posix()
# A fetch that adds objects and nothing else to a repository other worktrees share: no ref, no
# FETCH_HEAD, no tags, no pruning, no maintenance (which may repack or prune), no commit graph.
OBJECTS_ONLY: Final = (
    "--quiet",
    "--no-tags",
    "--no-prune",
    "--no-write-fetch-head",
    "--no-auto-maintenance",
    "--no-write-commit-graph",
    "--no-recurse-submodules",
)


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
    """The commit a job checks out to gate `revision` with the GTA it pins: `revision`'s tree,
    its parents `revision` and that GTA commit, fetched from the repository the same pin names
    (Sol r2, 31 Oct 2026). The same revision and pin make the same commit on every run
    (commit_environment), so a rerun asks the fleet the same set (fleet_set.py)."""
    requirement = pinned_requirement(revision, repository)
    commit = requirement.rsplit("@", 1)[1]
    borrowed(repository, mirrored(commit, gta_repository(requirement)), commit)
    git = tool("git")
    message = f"gate: {revision} with the GTA it pins, {commit}"
    argv = [git, "commit-tree", f"{revision}^{{tree}}", "-p", revision, "-p", commit, "-m", message]
    environment = commit_environment(repository, revision, commit)
    return run(argv, repository, environment, quiet=True).strip()


def borrowed(repository: Path, mirror: Path, commit: str) -> None:
    """GTA's `commit`, with all it reaches, in `repository`'s objects, fetched from `mirror`
    when missing; nothing else there changes (OBJECTS_ONLY): package worktrees share it."""
    git = tool("git")
    if capture([git, "-C", str(repository), "cat-file", "-e", f"{commit}^{{commit}}"]).returncode:
        argv = [git, "-C", str(repository), "fetch", *OBJECTS_ONLY, mirror.as_posix(), commit]
        if (fetched := capture(argv)).returncode:
            message = f"could not take the pinned GTA {commit} from {mirror}: {fetched.stderr}"
            raise GateError(message.strip())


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


def checkout_identity(checkout: Path, revision: str) -> str:
    """Inside a fleet job: the line saying what its checkout is, which it runs the gate from;
    refused unless its tree is `revision`'s, the commit the job gates: that commit, or its
    carrier (the job's snapshot is `revision` itself, local_run.prepare_snapshot)."""

    def resolved(name: str) -> str:
        answer = capture([tool("git"), "rev-parse", "--verify", "--quiet", name], cwd=checkout)
        return answer.stdout.strip() if answer.returncode == 0 else ""

    head = resolved("HEAD")
    if not head or resolved(f"{head}^{{tree}}") != resolved(f"{revision}^{{tree}}"):
        message = (
            f"the job's checkout {head[:9] or '(none)'} does not hold the tree of {revision[:9]}, "
            "the commit it gates"
        )
        raise GateError(message)
    if head == revision:
        return f"Checkout {head[:9]}: the commit it gates."
    return (
        f"Checkout {head[:9]}: the tree of {revision[:9]}, the commit it gates, carrying "
        f"{resolved(f'{head}^2')[:9] or 'nothing'} as its second parent."
    )


def serve_from_checkout(checkout: Path, job_folder: Path, revision: str) -> None:
    """Inside the job: answer git's SSH requests for GTA with the commit `revision` pins alone,
    from a checkout that holds `revision`'s tree (checkout_identity, which the log names).

    uv can't ask GitHub whether the pin names a commit (the repository is private), so it
    fetches every branch and HEAD. The fleet's shared repository has no HEAD and holds other
    projects' branches, so the job serves a repository of its own: one branch at the pinned
    commit, its objects borrowed from the shared repository, nothing copied."""
    print(checkout_identity(checkout, revision), flush=True)
    git, requirement = tool("git"), pinned_requirement(revision, checkout)
    commit = requirement.rsplit("@", 1)[1]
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
