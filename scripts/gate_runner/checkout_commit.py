"""The one commit a fleet job checks out, carrying the other commits the job reads.

A fleet job takes one git input, its checkout (the fleet's F150), and the fleet stages it by
pushing that commit, with every object it reaches, into the host's shared repository
(fleet-hosts copy.rs). So a job that reads more commits than the one it runs from checks out a
carrier: that commit's tree, with the commit as its first parent and the others after it. The
job then reads each of them by its commit from the shared repository. A commit of another
repository (GTA's mirror, RG_data) comes into this one first, objects only. The gate
(fleet_set.shipped_commit, gta_input), the sandbox (sandbox_runner.job) and the deploy
rehearsal (deploy_rehearse.py) use it."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from .common import GateError, capture, commit_environment, run, tool

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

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


def carrier(repository: Path, base: str, carried: Sequence[str]) -> str:
    """The commit a job checks out to run from `base` and read the `carried` commits: `base`
    itself when there is nothing else to carry, else a commit with `base`'s tree whose parents
    are `base` and the others, each once. The same commits make the same carrier on every run
    (commit_environment), so a rerun asks the fleet the same question."""
    others = list(dict.fromkeys(commit for commit in carried if commit != base))
    if not others:
        return base
    parents = [argument for commit in (base, *others) for argument in ("-p", commit)]
    message = f"carrier: {base} with {', '.join(others)}"
    argv = [tool("git"), "commit-tree", f"{base}^{{tree}}", *parents, "-m", message]
    environment = commit_environment(repository, base, *others)
    return run(argv, repository, environment, quiet=True).strip()


def borrowed(repository: Path, source: Path, commit: str) -> None:
    """`commit` of the repository at `source`, with all it reaches, in `repository`'s objects,
    fetched when missing; nothing else there changes (OBJECTS_ONLY): package worktrees share it."""
    git = tool("git")
    if capture([git, "-C", str(repository), "cat-file", "-e", f"{commit}^{{commit}}"]).returncode:
        argv = [git, "-C", str(repository), "fetch", *OBJECTS_ONLY, source.as_posix(), commit]
        if (fetched := capture(argv)).returncode:
            message = f"could not take {commit} from {source}: {fetched.stderr}"
            raise GateError(message.strip())


def identity(checkout: Path, base: str, needed: Sequence[str] = ()) -> str:
    """Inside a fleet job: the line naming its checkout, `base` (the commit it runs from) and
    the commits the checkout carries; refused unless the checkout's tree is `base`'s and each
    `needed` commit is in its repository."""

    def resolved(name: str) -> str:
        answer = capture([tool("git"), "rev-parse", "--verify", "--quiet", name], cwd=checkout)
        return answer.stdout.strip() if answer.returncode == 0 else ""

    head = resolved("HEAD")
    if not head or resolved(f"{head}^{{tree}}") != resolved(f"{base}^{{tree}}"):
        message = f"the job's checkout {head[:9] or '(none)'} does not hold the tree of {base[:9]}"
        raise GateError(message)
    if missing := [commit[:9] for commit in needed if not resolved(f"{commit}^{{commit}}")]:
        message = f"the job's checkout {head[:9]} carries no {', '.join(missing)}, which it reads"
        raise GateError(message)
    if head == base:
        return f"Checkout {head[:9]}: the commit it runs from."
    listed = capture([tool("git"), "rev-list", "--parents", "-n", "1", head], cwd=checkout)
    carried = ", ".join(parent[:9] for parent in listed.stdout.split()[2:]) or "nothing"
    return f"Checkout {head[:9]}: the tree of {base[:9]}, carrying {carried}."
