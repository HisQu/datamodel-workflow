"""`just gate --proof PATH...`: a package's new tests on the unchanged code, as one small fleet job
(Johannes, 7 Nov 2026, through the orchestrator; the fleet-jobs skill's "A proof job instead of a
local slot hold"). The proof commit is the base's tree with the named test files of HEAD, made
with `git commit-tree` through a temporary index: no worktree, no checkout, no hook, nothing
landed. Its own ref under fleet.PROOF_REFS holds it while its job runs, and goes once the job has
ended (fleet_set.run_set). The job runs only those tests and is red only when each fails on its
own (proof_run.py)."""

from __future__ import annotations

import os
import posixpath
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

from . import fleet
from .common import GateError, commit_environment, run, tool
from .plan import LANES, GateUnit

if TYPE_CHECKING:
    from collections.abc import Sequence

# Where a proof's tests live: the server's tests, and the connector's and the web app's, whose
# vitest finds test files anywhere in their package.
TEST_ROOTS: Final = ("server/tests/", "connector/", "frontend/")


def proof_items(paths: Sequence[str]) -> tuple[str, ...]:
    """The named tests as paths from the repository root with `/`, each keeping its `::test`
    part, once each; a path outside TEST_ROOTS, absolute, or leaving its root is refused before
    any commit is made."""
    items: list[str] = []
    for path in paths:
        file, separator, name = path.replace("\\", "/").partition("::")
        normal = posixpath.normpath(file) if file else ""
        if ":" in file or normal != file.rstrip("/") or not normal.startswith(TEST_ROOTS):
            message = (
                f"--proof takes test paths from the repository root under "
                f"{', '.join(TEST_ROOTS)}, not {path!r}"
            )
            raise GateError(message)
        items.append(normal + separator + name)
    return tuple(dict.fromkeys(items))


def proof_commit(repository: Path, base: str, tip: str, items: Sequence[str]) -> str:
    """`base` with the files `items` name taken from `tip`, as a commit whose one parent is
    `base`; the same base, tip and items make the same commit. A file `tip` lacks is refused."""
    git = tool("git")
    files = sorted({item.split("::", 1)[0] for item in items})
    listing = run(
        [git, "ls-tree", "-r", "-z", "--full-tree", tip, "--", *files], repository, quiet=True
    )
    entries = [entry.split("\t", 1) for entry in listing.split("\0") if entry]
    paths = {path for _, path in entries}
    if missing := [
        file for file in files if not any(p == file or p.startswith(f"{file}/") for p in paths)
    ]:
        message = f"--proof names what HEAD {tip[:9]} lacks: {', '.join(missing)}"
        raise GateError(message)
    with tempfile.TemporaryDirectory(prefix="dmw-proof-") as folder:
        index = {**os.environ, "GIT_INDEX_FILE": str(Path(folder) / "index")}
        run([git, "read-tree", base], repository, index, quiet=True)
        for header, path in entries:
            mode, _kind, blob = header.split()
            update = [git, "update-index", "--add", "--cacheinfo", f"{mode},{blob},{path}"]
            run(update, repository, index, quiet=True)
        tree = run([git, "write-tree"], repository, index, quiet=True).strip()
    message = f"proof: {', '.join(items)} of {tip[:9]} on {base[:9]}"
    argv = [git, "commit-tree", tree, "-p", base, "-m", message]
    return run(argv, repository, commit_environment(repository, tip, base), quiet=True).strip()


def proof_ref(repository: Path, commit: str) -> str:
    """The proof's own ref, named by its checkout and commit."""
    return f"{fleet.PROOF_REFS}{repository.name}/{commit[:12]}"


def proof_unit(commit: str, items: Sequence[str], workers: int | None = None) -> GateUnit:
    """The proof's one job: beside a MongoDB stack when it names server tests, which may need
    it; else without Docker."""
    lane = "proof-db" if any(item.startswith("server/") for item in items) else "proof"
    return GateUnit(
        revision=commit, lane=lane, stages=LANES[lane].stages, tests=tuple(items), workers=workers
    )
