"""What a package worktree's retire may move and its purge may remove (BV-11; scripts/worktrees.py).

`retirement` passes only when nothing in a worktree can be lost: its branch and every commit its
reflogs keep add nothing to origin/v2 (merged by content), its index and its tree match its HEAD
(index flags can't hide an edit) with nothing ignored but build folders and folders without a
file, it holds no other repository, bare ones and names by case included, it isn't locked, no
other worktree sits where its files would go, and nothing on the way to it, in it or beside it
is a link a delete could follow.
It lets pass the commits the owner file records as proofs, and refuses while an install in another
worktree is a link into the tree (WT-L). A retire runs them first with what Lords Command would take
back set aside, and again once it took it (worktree_lords.py, PI-13); what looks like one of
Lords' copies but stays still refuses.
A purge that stopped part way is finished under the same guards, with only removed tracked files
let pass; once its tree is gone, `purge_remains` guards what is left.
"""

from __future__ import annotations

import os
import re
import stat
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import tree_guard
from gate_runner.levels import INTEGRATION_REF
from gate_runner.snapshot import CHECK_ENVIRONMENTS, preserved_folders
from static_passes import RECORD
from worktree_hints import lords_hint, scratch_hint, settings_hint

SHARED_BRANCH: Final = "refs/heads/v2"
# Retired worktrees wait here, beside .local/wt, until a purge after the retention removes them.
RETIRED_FOLDER: Final = "wt-retired"
# Ignored folders a retire may move and a purge remove: installs and caches a package makes again.
BUILD_FOLDERS: Final = frozenset(
    {
        "node_modules",
        ".venv",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".import_linter_cache",
        "dist",
        "target",
    }
)
# DMW's own caches in a tree's `.local`, made again by the next check, so a retire may move them
# as it moves `.venv` (PI-11 r1 S1): the record of passed checks and the checks' environments.
LOCAL: Final = Path(".local")
LOCAL_CACHES: Final = frozenset({RECORD.parent, CHECK_ENVIRONMENTS})
# What a package keeps beside its tree, moved and removed with it (cleanup-worktrees.ps1's list).
BESIDE: Final = (".scratch", ".logs", ".owner.toml")
REPARSE_POINT: Final = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
# A folder holding these is a git repository, a bare one without a working tree too. Compared
# casefolded: on Windows `head` is a repository's HEAD; elsewhere the match only refuses more.
BARE_REPOSITORY: Final = frozenset({"head", "objects", "refs"})
# A `node_modules` keeps scoped packages one folder deeper, `@scope/<package>`.
SCOPED_PACKAGE: Final = "@"
COMMIT_ID: Final = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
# Names Windows reads as a device, also with an extension (`aux`, `nul.txt`), though Git Bash makes
# real folders of them (review r3 fix check A).
DEVICES: Final = frozenset(
    {"con", "prn", "aux", "nul", "conin$", "conout$"}
    | {f"{port}{number}" for port in ("com", "lpt") for number in "0123456789\u00b9\u00b2\u00b3"}
)


class Refused(Exception):  # noqa: N818 - the refusal is the message
    """Why a worktree is not made, retired or purged."""


@dataclass(frozen=True, slots=True)
class Registration:
    branch: str
    """The branch ref, "" when detached."""
    locked: bool


def git(repository: Path, *arguments: str) -> str:
    return subprocess.run(  # noqa: S603 - fixed git argv
        ["git", "-C", str(repository), *arguments],  # noqa: S607
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout


def succeeds(repository: Path, *arguments: str) -> bool:
    command = ["git", "-C", str(repository), *arguments]
    return subprocess.run(command, capture_output=True, check=False).returncode == 0  # noqa: S603


def worktrees(repository: Path) -> dict[Path, Registration]:
    """Each registered worktree's path as git records it, its branch and whether it's locked."""
    found: dict[Path, Registration] = {}
    path: Path | None = None
    for line in git(repository, "worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            path = Path(line.removeprefix("worktree "))
            found[path] = Registration("", locked=False)
        elif path is not None and line.startswith("branch "):
            found[path] = Registration(line.removeprefix("branch "), found[path].locked)
        elif path is not None and (line == "locked" or line.startswith("locked ")):
            found[path] = Registration(found[path].branch, locked=True)
    return found


def worktree_root(repository: Path) -> Path:
    """`.local/wt` beside the shared checkout, the worktree on branch v2."""
    for path, registration in worktrees(repository).items():
        if registration.branch == SHARED_BRANCH:
            return path.parent / ".local" / "wt"
    message = "no worktree is on branch v2, so .local/wt has no place"
    raise Refused(message)


def merged(repository: Path, revision: str) -> bool:
    """True when merging the revision into origin/v2 changes nothing: merged by content."""
    result = subprocess.run(  # noqa: S603
        ["git", "-C", str(repository), "merge-tree", "--write-tree", INTEGRATION_REF, revision],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    tip_tree = git(repository, "rev-parse", f"{INTEGRATION_REF}^{{tree}}").strip()
    return result.returncode == 0 and result.stdout.split("\n", 1)[0] == tip_tree


def is_link(path: Path | os.DirEntry[str]) -> bool:
    """A symlink, junction or other reparse point, looked at without following it; a directory
    entry answers from what `os.scandir` read, on Windows without asking the system again."""
    info = path.stat(follow_symlinks=False)
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & REPARSE_POINT
    )


def refuse_links(paths: list[Path]) -> None:
    """Refuse before anything is read through a link."""
    if links := [str(path) for path in paths if os.path.lexists(path) and is_link(path)]:
        message = "links a delete could follow:\n  " + "\n  ".join(links)
        raise Refused(message)


def beside_of(folder: Path, package: str) -> list[Path]:
    """What a package keeps beside its tree in `folder`, as far as it exists."""
    return [
        folder / f"{package}{suffix}"
        for suffix in BESIDE
        if os.path.lexists(folder / f"{package}{suffix}")
    ]


@dataclass(frozen=True, slots=True)
class Contents:
    """What a scan saw: what a delete must not touch, the bytes and every file of the rest."""

    found: list[str]
    size: int
    files: list[str]


def registered_here(repository: Path, tree: Path) -> bool:
    """True when the tree's `.git` is a file naming an entry in this repository's own worktrees
    folder whose `gitdir` names this tree's `.git` back: this exact worktree, not another's."""
    git_file = tree / ".git"
    try:
        if is_link(git_file) or not git_file.is_file():
            return False
        text = git_file.read_text(encoding="utf-8", errors="replace").strip()
        if not text.startswith("gitdir: "):
            return False
        common = git(repository, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
        # A relative path counts from the file's folder; Path compares casefolded on Windows.
        admin = (tree / text.removeprefix("gitdir: ")).resolve()
        if admin.parent != (Path(common) / "worktrees").resolve():
            return False
        backlink = (admin / "gitdir").read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return False
    return (admin / backlink).resolve() == git_file.resolve()


def read_as_another(name: str) -> bool:
    """A name Windows reads as something else: ending in a dot or a space, as its trimmed twin, or
    a device's. Git and the guards then see nothing of what it holds, while a delete through a
    long path (`long_path`) removes it (review r3 F1 and its fix check A)."""
    stem = name.split(".", maxsplit=1)[0].rstrip(" ").casefold()
    return name != name.rstrip(". ") or stem in DEVICES


def scan(repository: Path, tree: Path, beside: list[Path]) -> Contents:
    """What a delete must not touch (a link it could follow, another repository: a `.git`, or a
    bare one's HEAD, objects and refs, a name Windows reads as another: `read_as_another`), in
    the tree and beside it, whether or not the tree is there still. The tree's `.git` is exempt
    only as this repository's registration."""
    found: list[str] = []
    files: list[str] = []
    size = 0
    own_git = registered_here(repository, tree)
    stack = [path for path in (tree, *beside) if path.is_dir() and not is_link(path)]
    while stack:
        current = stack.pop()
        names: set[str] = set()
        with os.scandir(current) as entries:
            for entry in entries:
                name = entry.name.casefold()
                names.add(name)
                if read_as_another(entry.name):
                    rename = "a name Windows reads as another (rename it by hand)"
                    found.append(f'{rename}: "{entry.path}"')
                elif is_link(entry):
                    found.append(f"a link: {entry.path}")
                elif name == ".git" and not (own_git and current == tree):
                    found.append(f"another repository: {entry.path}")
                elif entry.is_dir(follow_symlinks=False):
                    stack.append(Path(entry.path))
                else:
                    size += entry.stat(follow_symlinks=False).st_size
                    files.append(entry.path)
        if names >= BARE_REPOSITORY:
            found.append(f"another repository: {current}")
    loose = [path for path in beside if path.is_file()]
    files += [str(path) for path in loose]
    return Contents(found, size + sum(path.stat().st_size for path in loose), files)


def linked_packages(modules: Path) -> list[str]:
    """The links among the packages and scoped packages of a `node_modules`."""
    found: list[str] = []
    folders = [modules]
    while folders:
        folder = folders.pop()
        with os.scandir(folder) as entries:
            for entry in entries:
                if is_link(entry):
                    found.append(entry.path)
                elif folder == modules and entry.name.startswith(SCOPED_PACKAGE):
                    folders += [Path(entry.path)] if entry.is_dir(follow_symlinks=False) else []
    return found


def links_into(registered: dict[Path, Registration], tree: Path, retired: Path) -> list[str]:
    """Links in other worktrees that lead into `tree` or to a folder holding it, looked for where
    installs are: the gate's list of them (`preserved_folders`) and, in a `node_modules`, its
    packages and scoped packages, where `npm link` writes. So an install one borrows from the tree
    is seen, such as PK-4+5's `frontend/node_modules` junction into permissions-page (31 Oct 2026).
    A link anywhere else is not: once the tree moves it dangles, which costs an install or a new
    link, never work. Trees in `retired` aren't opened: `scan` let none with a link in there. A
    `node_modules` that can't be read refuses."""
    inside = Path(os.path.realpath(tree))
    found: list[str] = []
    for other in registered:
        if other == tree or other.is_relative_to(retired):
            continue
        try:
            for place in preserved_folders(other):
                paths = [str(other / place)]
                paths += linked_packages(other / place) if place.name == "node_modules" else []
                for path in paths:
                    target = Path(os.path.realpath(path))
                    if target.is_relative_to(inside) or inside.is_relative_to(target):
                        found.append(path)
        except OSError as error:
            message = f"another worktree can't be searched for links into {tree}: {error}"
            raise Refused(message) from error
    return sorted(found)


def recorded_proofs(owner_file: Path) -> frozenset[str]:
    """The commits the package's owner file records as proofs, each a `[[proofs]]` table with its
    full `commit` and a `reason`: red checks and the like, which only a reflog keeps on purpose.
    None without the file; a proof without its full commit or a reason refuses."""
    if not owner_file.is_file():
        return frozenset()
    try:
        proofs = tomllib.loads(owner_file.read_text(encoding="utf-8")).get("proofs", [])
    except (OSError, ValueError) as error:  # TOMLDecodeError is a ValueError
        message = f"{owner_file.name} can't be read for its proofs ({error})"
        raise Refused(message) from error
    if not isinstance(proofs, list) or not all(
        isinstance(proof, dict)
        and COMMIT_ID.fullmatch(str(proof.get("commit", "")))
        and str(proof.get("reason", "")).strip()
        for proof in proofs
    ):
        message = f"{owner_file.name}: each [[proofs]] needs its full commit and a reason"
        raise Refused(message)
    return frozenset(str(proof["commit"]) for proof in proofs)


def dropped_work(repository: Path, tree: Path | None, branch: str) -> list[str]:
    """Commits only the branch's or the worktree's reflog keeps, with changes origin/v2 lacks."""
    tip = git(repository, "rev-parse", branch).strip()
    logged = set(
        git(repository, "reflog", "show", "--format=%H", f"refs/heads/{branch}", "--").split()
    )
    if tree is not None:
        logged |= set(git(tree, "reflog", "show", "--format=%H", "HEAD", "--").split())
    return sorted(
        commit
        for commit in logged
        if not succeeds(repository, "merge-base", "--is-ancestor", commit, tip)
        and not merged(repository, commit)
    )


def ignored(tree: Path) -> list[str]:
    """What git ignores in the tree, as paths relative to it; an ignored folder is one path."""
    status = git(
        tree, "status", "--porcelain=v1", "-z", "--ignored=matching", "--untracked-files=all"
    )
    return [entry[3:].rstrip("/") for entry in status.split("\0") if entry.startswith("!! ")]


def long_path(path: Path) -> Path:
    """`path` as Windows reads it without trimming a name's trailing dots or spaces or limiting its
    length (`\\\\?\\`); elsewhere `path` itself."""
    return Path("\\\\?\\" + str(path)) if sys.platform == "win32" else path


def beyond_set_aside(tree: Path, path: Path, set_aside: frozenset[Path]) -> list[str]:
    """What of the ignored `path` could be lost: what is neither in or under a path `set_aside`
    nor a folder holding no file, each named by its highest folder that holds no set-aside path.
    Git names an ignored folder whole (`.claude/`) where Lords names its copies inside it
    (`.claude/skills/<skill>`); once Lords took them back, the empty folders it may leave (git
    still names `.claude/`) pass. A link is named, never followed; an NTFS stream on a folder is
    not seen (as `retire` says). Read by directory entries under `long_path`, so a name with a
    trailing dot is never taken for its trimmed twin (review r1 S1), and without recursion (S2)."""
    if any(path.is_relative_to(aside) for aside in set_aside):
        return []
    found: list[Path] = []
    stack = [path]
    if is_link(long_path(tree / path)) or not long_path(tree / path).is_dir():
        found, stack = [path], []
    while stack:
        folder = stack.pop()
        with os.scandir(long_path(tree / folder)) as entries:
            for entry in entries:
                inner = folder / entry.name
                if any(inner.is_relative_to(aside) for aside in set_aside):
                    continue
                if is_link(entry) or not entry.is_dir(follow_symlinks=False):
                    found.append(inner)
                else:
                    stack.append(inner)

    def named(each: Path) -> str:
        for parent in (parent for parent in each.parents if parent.is_relative_to(path)):
            if any(aside.is_relative_to(parent) for aside in set_aside):
                break
            each = parent
        return each.as_posix()

    return sorted({named(each) for each in found})


def outside_build_folders(tree: Path, set_aside: frozenset[str] = frozenset()) -> list[str]:
    """What git ignores in the tree that no install, build or DMW check makes again and that could
    be lost (beyond_set_aside); `.local` is read entry by entry, so DMW's own caches there pass and
    anything else in it is named."""
    aside = frozenset(map(Path, set_aside))
    outside: list[str] = []
    for path in ignored(tree):
        local = tree / path
        if Path(path) == LOCAL and local.is_dir() and not is_link(local):
            with os.scandir(local) as entries:
                outside += [
                    f"{path}/{entry.name}"
                    for entry in entries
                    if Path(path, entry.name) not in LOCAL_CACHES
                ]
        elif Path(path).name not in BUILD_FOLDERS:
            outside += beyond_set_aside(tree, Path(path), aside)
    return outside


def refuse_unlanded(
    repository: Path, tree: Path | None, branch: str, owner_file: Path | None = None
) -> None:
    """Refuse a branch with changes origin/v2 lacks, also in commits only a reflog keeps, but for
    those its owner file records as proofs."""
    if not merged(repository, branch):
        message = (
            f"{branch} adds changes {INTEGRATION_REF} lacks (fetch first if it was just pushed)"
        )
        raise Refused(message)
    if dropped := dropped_work(repository, tree, branch):
        proofs = recorded_proofs(owner_file) if owner_file is not None else frozenset()
        if kept := [commit for commit in dropped if commit not in proofs]:
            message = f"reflogs keep commits {INTEGRATION_REF} lacks:\n  " + "\n  ".join(kept)
            hint = "\n(a proof kept on purpose: a [[proofs]] in its owner file, commit and reason)"
            raise Refused(message + hint)


def purge_remains(repository: Path, root: Path, package: str) -> None:
    """Refuse unless a purge that stopped after removing the tree left only a merged branch,
    nothing only its reflog keeps: what sits beside goes first, so anything there came after."""
    tree, branch = root / package, f"wt/{package}"
    refuse_links([root.parent, root])
    if tree in worktrees(repository):
        message = f"{tree} is gone but still registered (`git worktree list`)"
        raise Refused(message)
    if beside := beside_of(root, package):
        message = "put beside after the purge removed the tree:\n  " + "\n  ".join(map(str, beside))
        raise Refused(message)
    if succeeds(repository, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"):
        refuse_unlanded(repository, None, branch, root / f"{package}.owner.toml")


def retirement(  # noqa: PLR0912, PLR0913 - every guard a retire or purge runs, in one place
    repository: Path,
    root: Path,
    package: str,
    *,
    purge_stopped: bool = False,
    set_aside: frozenset[str] = frozenset(),
    at: Path | None = None,
) -> tuple[Path, list[Path], int]:
    """The tree in `root`, what beside it goes too, and their size, once every guard has passed:
    before a retire moves it, and again before a purge removes it. A purge that stopped part way
    removed tracked files, so then those may be missing, and nothing else may differ. Before Lords
    acts, a retire sets aside the ignored paths it would take back (worktree_lords.py). `at`: the
    folder a stopped retire moved the tree to, what beside it is still in `root`."""
    tree, branch = (at or root) / package, f"wt/{package}"
    owner_file = root / f"{package}.owner.toml"
    if not owner_file.is_file():  # a stopped retire may have moved it beside the tree
        owner_file = tree.parent / owner_file.name
    if purge_stopped and not os.path.lexists(tree):
        purge_remains(repository, root, package)
        return tree, [], 0
    registered = worktrees(repository)
    beside = beside_of(root, package)
    # Nothing is read through a link: the tree, what's beside it and the folders above them.
    refuse_links([root.parent, root, tree, *beside])
    registration = registered.get(tree)
    if registration is None or registration.branch != f"refs/heads/{branch}":
        message = f"{tree} is no registered worktree on {branch}"
        raise Refused(message)
    if registration.locked:
        message = f"{tree} is locked (`git worktree unlock` it first if it may go)"
        raise Refused(message)
    others = [
        str(path)
        for path in registered
        if path != tree and any(path == target or path.is_relative_to(target) for target in beside)
    ]
    if others:
        message = "other worktrees sit where this one's files would go:\n  " + "\n  ".join(others)
        raise Refused(message)
    # Before any git in the tree: its `.git` must name this registration, which names it back.
    if not registered_here(repository, tree):
        message = f"{tree}/.git isn't its own: another repository's or another worktree's"
        raise Refused(message)
    refuse_unlanded(repository, tree, branch, owner_file)
    if not succeeds(tree, "diff-index", "--cached", "--quiet", "HEAD", "--"):
        staged = git(tree, "diff-index", "--cached", "--name-only", "HEAD", "--").split()
        message = "staged changes, which only the index holds:\n  " + "\n  ".join(staged)
        raise Refused(message)
    # The working tree as `git add --all` would take it, index flags cleared (tree_guard). A purge
    # removes what git ignores while its rules stand, and those rules last (`remove_all`), so after
    # a stop `add` meets no build folder, and only removed tracked files may differ.
    head_tree = git(tree, "rev-parse", "HEAD^{tree}").strip()
    working_tree = tree_guard.tree_state(tree).tree
    if working_tree != head_tree:
        changed = git(tree, "diff-tree", "-r", "--name-status", head_tree, working_tree)
        if unexpected := [
            line for line in changed.splitlines() if not (purge_stopped and line.startswith("D\t"))
        ]:
            message = "changes or untracked files, also behind index flags:\n  " + "\n  ".join(
                unexpected
            )
            raise Refused(message + scratch_hint(package))
    if outside := outside_build_folders(tree, set_aside):
        message = "ignored files outside build folders:\n  " + "\n  ".join(outside)
        hints = lords_hint(outside) + settings_hint(tree, outside)
        raise Refused(message + hints + scratch_hint(package))
    if Path.cwd().resolve().is_relative_to(tree.resolve()):
        message = f"the working directory is inside {tree}"
        raise Refused(message)
    contents = scan(repository, tree, beside)
    if contents.found:
        message = "what a delete must not touch:\n  " + "\n  ".join(contents.found[:10])
        raise Refused(message)
    # Last, so what it saw is seconds old when the tree moves or goes.
    if borrowed := links_into(registered, tree, root.parent / RETIRED_FOLDER):
        message = "links in other worktrees lead into it (remove them first):\n  "
        raise Refused(message + "\n  ".join(borrowed))
    return tree, beside, contents.size
