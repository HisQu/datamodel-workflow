"""`just gate --proof PATH...`: a package's new tests on the unchanged code, as one small fleet job
(Johannes, 7 Nov 2026, through the orchestrator; the fleet-jobs skill's "A proof job instead of a
local slot hold"). The proof commit is the base's tree with the named test files of HEAD, made
with `git commit-tree` through a temporary index: no worktree, no checkout, no hook, nothing
landed. Its own ref under fleet.PROOF_REFS holds it while its job runs, and goes once the job has
ended (fleet_set.run_set). The job runs only those tests and is red only when each fails on its
own (proof_run.py)."""

from __future__ import annotations

import ast
import os
import posixpath
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

from . import fleet
from .common import GateError, capture, commit_environment, run, tool
from .fleet_set import SET_SLOT
from .plan import LANES, GateUnit

if TYPE_CHECKING:
    from collections.abc import Sequence

# What a proof may lay on the unchanged code: the server's test tree (its Python files), the
# connector's test tree (tests, fakes, support), and the web app's test files (its vitest include,
# frontend/vite.config.ts); never production code, which would no longer be unchanged (Sol r1 S5).
TEST_FILES: Final = "server/tests/**.py, connector/test/**, frontend/**.test.ts or .test.mjs"


def is_test_file(path: str) -> bool:
    if path.startswith("server/tests/"):
        return path.endswith(".py")
    if path.startswith("frontend/"):
        return path.endswith((".test.ts", ".test.mjs"))
    return path.startswith("connector/test/")


def proof_items(paths: Sequence[str]) -> tuple[str, ...]:
    """The named tests as paths from the repository root with `/`, each keeping its `::test`
    part, once each; a path that is no test file (TEST_FILES), absolute, or leaving its root is
    refused before any commit is made."""
    items: list[str] = []
    for path in paths:
        file, separator, name = path.replace("\\", "/").partition("::")
        normal = posixpath.normpath(file) if file else ""
        if ":" in file or normal != file or not is_test_file(normal):
            message = (
                f"--proof takes test files from the repository root ({TEST_FILES}), not {path!r}"
            )
            raise GateError(message)
        items.append(normal + separator + name)
    return tuple(dict.fromkeys(items))


def server_tests_in(source: str) -> dict[str, str]:
    """Each pytest test a server test module defines, its `::` name with its class, and its code
    as parsed, so a reformatting changes nothing; none when the text doesn't parse."""
    try:
        module = ast.parse(source)
    except SyntaxError:
        return {}
    found: dict[str, str] = {}
    for node in module.body:
        if isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            tests = [(f"{node.name}::", each) for each in node.body]
        else:
            tests = [("", node)]
        for prefix, test in tests:
            if isinstance(test, ast.FunctionDef | ast.AsyncFunctionDef) and test.name[:4] == "test":
                found[prefix + test.name] = ast.dump(test)
    return found


def new_server_tests(
    repository: Path, base: str, tip: str, items: Sequence[str]
) -> tuple[str, ...]:
    """The items, each server test file named whole as the tests `tip` adds or changes in it, so
    its tests already on `base` don't judge the proof (17 Nov: one passed on the base and the new
    ones' red read as failed). A file `base` lacks stays whole; one that adds nothing is refused."""
    expanded: list[str] = []
    for item in items:
        if "::" in item or not item.startswith("server/"):
            expanded.append(item)
            continue
        old = capture([tool("git"), "show", f"{base}:{item}"], cwd=repository)
        if old.returncode != 0:  # a new file: every test in it is new
            expanded.append(item)
            continue
        new = server_tests_in(run([tool("git"), "show", f"{tip}:{item}"], repository, quiet=True))
        before = server_tests_in(old.stdout)
        added = [f"{item}::{name}" for name, code in new.items() if before.get(name) != code]
        if not added:
            message = f"--proof names {item}, whose tests are all on the base as they are: `::` one"
            raise GateError(message)
        expanded += added
    return tuple(dict.fromkeys(expanded))


def proof_commit(repository: Path, base: str, tip: str, items: Sequence[str]) -> str:
    """`base` with the files `items` name taken from `tip`, as a commit whose one parent is
    `base`; the same base, tip and items make the same commit. What isn't a file at `tip`, a
    folder or a path `tip` lacks, is refused (attack 12)."""
    git = tool("git")
    files = sorted({item.split("::", 1)[0] for item in items})
    listing = run(
        [git, "ls-tree", "-r", "-z", "--full-tree", tip, "--", *files], repository, quiet=True
    )
    entries = [entry.split("\t", 1) for entry in listing.split("\0") if entry]
    if not_files := sorted(set(files) - {path for _, path in entries}):
        message = f"--proof names what is not a file at HEAD {tip[:9]}: {', '.join(not_files)}"
        raise GateError(message)
    # A folder's files are listed beside the named files; only the named ones are laid on.
    entries = [entry for entry in entries if entry[1] in files]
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


def proof_refs(repository: Path) -> str:
    """Where a proof of this checkout keeps its commit: a ref named by its set (fleet_set's
    SET_SLOT), so each set has its own and the same proof asked again names the same one."""
    return f"{fleet.PROOF_REFS}{repository.name}/{SET_SLOT}"


def proof_unit(commit: str, items: Sequence[str], workers: int | None = None) -> GateUnit:
    """The proof's one job: beside a MongoDB stack when it names server tests, which may need
    it; else without Docker."""
    lane = "proof-db" if any(item.startswith("server/") for item in items) else "proof"
    return GateUnit(
        revision=commit, lane=lane, stages=LANES[lane].stages, tests=tuple(items), workers=workers
    )
