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
from typing import TYPE_CHECKING, Final, TypeGuard

from . import fleet
from .common import GateError, capture, commit_environment, run, tool
from .fleet_set import SET_SLOT
from .plan import LANES, GateUnit
from .selection import is_test_module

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


def is_test(node: ast.stmt) -> TypeGuard[ast.FunctionDef | ast.AsyncFunctionDef]:
    return isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name[:4] == "test"


def split_tests(source: str) -> tuple[dict[str, str], str]:
    """A server test module's tests by their `::` names, each as parsed code, and the parsed code
    of everything else in it; ValueError when its tests can't be told apart from the rest: it
    doesn't parse, or a test class inherits, so tests it gains from elsewhere are never named."""
    try:
        module = ast.parse(source)
    except SyntaxError as error:
        message = "it doesn't parse"
        raise ValueError(message) from error
    classes = [n for n in module.body if isinstance(n, ast.ClassDef) and n.name.startswith("Test")]
    if inheriting := [node.name for node in classes if node.bases or node.keywords]:
        message = f"its class {inheriting[0]} inherits"
        raise ValueError(message)
    tests: dict[str, str] = {}
    scopes: list[tuple[str, ast.Module | ast.ClassDef]] = [("", module)]
    for prefix, scope in scopes + [(f"{node.name}::", node) for node in classes]:
        tests |= {f"{prefix}{each.name}": ast.dump(each) for each in scope.body if is_test(each)}
        scope.body = [each for each in scope.body if not is_test(each)]
    return tests, ast.dump(module)


def changed_tests(before: str, after: str, support: Sequence[str]) -> list[str]:
    """The `::` names of the tests `after` adds or changes against `before`; ValueError when
    anything else could change what its other tests do: the code beside its tests, or a module
    under server/tests that isn't a test module (a conftest, a support module), in `support`."""
    tests_before, rest_before = split_tests(before)
    tests_after, rest_after = split_tests(after)
    if rest_before != rest_after:
        message = "code beside its tests changed"
        raise ValueError(message)
    if support:
        message = f"{', '.join(support)} changed"
        raise ValueError(message)
    return [name for name, code in tests_after.items() if tests_before.get(name) != code]


def new_server_tests(
    repository: Path, base: str, tip: str, items: Sequence[str]
) -> tuple[str, ...]:
    """The items, each server test file named whole as the tests `tip` adds or changes in it, so
    its tests already on `base` don't judge the proof (17 Nov: one passed on the base and the new
    ones' red read as failed); refused where that isn't provably all that changed (Sol, 18 Nov),
    asking for the tests by name. A file `base` lacks stays whole; one adding no test is refused."""
    git = tool("git")
    changed = run(
        [git, "diff", "--name-only", base, tip, "--", "server/tests"], repository, quiet=True
    )
    support = [path for path in changed.split() if not is_test_module(path)]
    expanded: list[str] = []
    for item in items:
        old = capture([git, "show", f"{base}:{item}"], cwd=repository)
        # A test named, a file not the server's, or a new file, whose every test is new: as it is.
        if "::" in item or not item.startswith("server/") or old.returncode != 0:
            expanded.append(item)
            continue
        after = run([git, "show", f"{tip}:{item}"], repository, quiet=True)
        try:
            added = changed_tests(old.stdout, after, support)
        except ValueError as why:
            message = f"--proof names {item} whole, and {why}: name its tests with `::`"
            raise GateError(message) from why
        if not added:
            message = f"--proof names {item}, whose tests are all on the base as they are: `::` one"
            raise GateError(message)
        expanded += [f"{item}::{name}" for name in added]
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
