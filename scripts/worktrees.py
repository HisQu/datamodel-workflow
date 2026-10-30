"""`just wt`: one owner for a package worktree's life (BV-11), replacing cleanup-worktrees.ps1.

A package worktree is `.local/wt/<package>` beside the shared checkout (the worktree on branch v2),
on branch `wt/<package>`, with `<package>.owner.toml` beside it. `retire` moves one to
`.local/wt-retired` only when nothing in it can be lost: its branch and every commit its reflogs
keep add nothing to origin/v2 (merged by content), its index and its tree match its HEAD (index
flags can't hide an edit) with nothing ignored but build folders, it holds no other repository,
bare ones included, it isn't locked, and nothing on the way to it, in it or beside it is a link a
delete could follow. `purge` removes what was retired before the retention, after the same guards
again; what they can't see stays recoverable until then. Both are dry runs unless --yes.

  worktrees.py new <package> --owner TEXT --expires YYYY-MM-DD
  worktrees.py retire <package> [--yes]
  worktrees.py purge [--days N] [--yes]
  worktrees.py list [--stale]
"""

from __future__ import annotations

import argparse
import datetime
import os
import re
import shutil
import stat
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

import tree_guard
from gate_runner.levels import INTEGRATION_REF

if TYPE_CHECKING:
    from collections.abc import Callable

REPOSITORY: Final = Path(__file__).resolve().parents[1]
SHARED_BRANCH: Final = "refs/heads/v2"
# No dots: a package can't be named like another's `.logs` or `.scratch` beside it.
PACKAGE_NAME: Final = re.compile(r"[a-z0-9][a-z0-9-]*")
ISO_DATE: Final = re.compile(r"\d{4}-\d{2}-\d{2}")
CONTROL: Final = re.compile(r"[\x00-\x1f\x7f]")
# Ignored folders a retire may delete: installs and caches the package can make again.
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
# What a package keeps beside its tree, removed with it (cleanup-worktrees.ps1's target list).
BESIDE: Final = (".scratch", ".logs", ".owner.toml")
# Retired worktrees wait here, beside .local/wt, until a purge after the retention removes them.
# RETENTION_DAYS is the orchestrator's choice (30 Oct) and its one owner: `purge --days` defaults to it.
RETIRED_FOLDER: Final = "wt-retired"
RETIRED_MARK: Final = ".retired"
RETENTION_DAYS: Final = 7
REPARSE_POINT: Final = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
# A folder holding these is a git repository, a bare one without a working tree too. Compared
# casefolded: on Windows `head` is a repository's HEAD; elsewhere the match only refuses more.
BARE_REPOSITORY: Final = frozenset({"head", "objects", "refs"})


class Refused(Exception):  # noqa: N818 - the refusal is the message
    """Why a worktree is not made or retired."""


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


def toml_string(value: str) -> str:
    """A TOML basic string; `main` refuses control characters in what goes into one."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def expiry(owner_file: Path) -> datetime.date | str | None:
    """The last date in the owner file's `expires`, which may also name a condition; why it
    can't be read, as text."""
    try:
        expires = str(tomllib.loads(owner_file.read_text(encoding="utf-8")).get("expires", ""))
        dates = ISO_DATE.findall(expires)
        return datetime.date.fromisoformat(dates[-1]) if dates else None
    except (OSError, ValueError) as error:  # TOMLDecodeError is a ValueError
        return f"unreadable owner file ({error})"


def new(repository: Path, package: str, owner: str, expires: datetime.date) -> None:
    root = worktree_root(repository)
    tree, branch = root / package, f"wt/{package}"
    if any(os.path.lexists(root / f"{package}{suffix}") for suffix in ("", *BESIDE)):
        message = f"{tree}, or a file or folder beside it, exists already"
        raise Refused(message)
    base = git(repository, "rev-parse", "--short", INTEGRATION_REF).strip()
    git(repository, "worktree", "add", "--quiet", "-b", branch, str(tree), INTEGRATION_REF)
    fields = {
        "owner": owner,
        "branch": branch,
        "base": f"{INTEGRATION_REF} at {base}",
        "created": datetime.datetime.now(tz=datetime.UTC).date().isoformat(),
        "expires": expires.isoformat(),
    }
    owner_file = "".join(f"{key} = {toml_string(value)}\n" for key, value in fields.items())
    (root / f"{package}.owner.toml").write_text(owner_file, encoding="utf-8")
    print(f"Made {tree} on {branch} from {INTEGRATION_REF} at {base}; nothing installed.")  # noqa: T201


def is_link(path: Path) -> bool:
    """A symlink, junction or other reparse point, looked at without following it."""
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & REPARSE_POINT
    )


def scan(tree: Path, beside: list[Path]) -> tuple[list[str], int]:
    """What a delete must not touch (a link it could follow, another repository: a `.git`, or a
    bare one's HEAD, objects and refs), and the bytes of everything else. The tree's own `.git`
    file is its registration."""
    found, size, stack = [], 0, [tree, *(path for path in beside if path.is_dir())]
    while stack:
        current = stack.pop()
        names: set[str] = set()
        with os.scandir(current) as entries:
            for entry in entries:
                name = entry.name.casefold()
                names.add(name)
                own_git = current == tree and name == ".git"
                if is_link(Path(entry.path)):
                    found.append(f"a link: {entry.path}")
                elif name == ".git" and not own_git:
                    found.append(f"another repository: {entry.path}")
                elif entry.is_dir(follow_symlinks=False):
                    stack.append(Path(entry.path))
                else:
                    size += entry.stat(follow_symlinks=False).st_size
        if names >= BARE_REPOSITORY:
            found.append(f"another repository: {current}")
    return found, size + sum(path.stat().st_size for path in beside if path.is_file())


def dropped_work(repository: Path, tree: Path, branch: str) -> list[str]:
    """Commits only the branch's or the worktree's reflog keeps, with changes origin/v2 lacks."""
    tip = git(repository, "rev-parse", branch).strip()
    logged = set(
        git(repository, "reflog", "show", "--format=%H", f"refs/heads/{branch}", "--").split()
    )
    logged |= set(git(tree, "reflog", "show", "--format=%H", "HEAD", "--").split())
    return sorted(
        commit
        for commit in logged
        if not succeeds(repository, "merge-base", "--is-ancestor", commit, tip)
        and not merged(repository, commit)
    )


def retirement(repository: Path, root: Path, package: str) -> tuple[Path, list[Path], int]:
    """The tree in `root`, what beside it goes too, and their size, once every guard has passed:
    before a retire moves it, and again before a purge removes it."""
    tree, branch = root / package, f"wt/{package}"
    registered = worktrees(repository)
    beside = [
        root / f"{package}{suffix}"
        for suffix in BESIDE
        if os.path.lexists(root / f"{package}{suffix}")
    ]
    # Nothing is read through a link: the tree, what's beside it and the folders above them.
    links = [
        str(path)
        for path in (root.parent, root, tree, *beside)
        if os.path.lexists(path) and is_link(path)
    ]
    if links:
        message = "links a delete could follow:\n  " + "\n  ".join(links)
        raise Refused(message)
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
    if not merged(repository, branch):
        message = (
            f"{branch} adds changes {INTEGRATION_REF} lacks (fetch first if it was just pushed)"
        )
        raise Refused(message)
    if not succeeds(tree, "diff-index", "--cached", "--quiet", "HEAD", "--"):
        staged = git(tree, "diff-index", "--cached", "--name-only", "HEAD", "--").split()
        message = "staged changes, which only the index holds:\n  " + "\n  ".join(staged)
        raise Refused(message)
    # The working tree as `git add --all` would take it, index flags cleared (tree_guard).
    head_tree = git(tree, "rev-parse", "HEAD^{tree}").strip()
    working_tree = tree_guard.tree_state(tree).tree
    if working_tree != head_tree:
        changed = git(tree, "diff-tree", "-r", "--name-only", head_tree, working_tree).split()
        message = "changes or untracked files, also behind index flags:\n  " + "\n  ".join(changed)
        raise Refused(message)
    status = git(tree, "status", "--porcelain=v1", "--ignored=matching", "--untracked-files=all")
    ignored = [
        line
        for line in status.splitlines()
        if line.startswith("!! ") and Path(line[3:].rstrip("/")).name not in BUILD_FOLDERS
    ]
    if ignored:
        message = "ignored files outside build folders:\n  " + "\n  ".join(ignored)
        raise Refused(message)
    if dropped := dropped_work(repository, tree, branch):
        message = f"reflogs keep commits {INTEGRATION_REF} lacks:\n  " + "\n  ".join(dropped)
        raise Refused(message)
    if Path.cwd().resolve().is_relative_to(tree.resolve()):
        message = f"the working directory is inside {tree}"
        raise Refused(message)
    found, size = scan(tree, beside)
    if found:
        message = "what a delete must not touch:\n  " + "\n  ".join(found[:10])
        raise Refused(message)
    return tree, beside, size


def remove(path: Path) -> None:
    """Remove a folder or file, long paths and read-only files included."""
    long = Path("\\\\?\\" + str(path)) if sys.platform == "win32" else path

    def writable_again(function: Callable[[str], object], name: str, _error: BaseException) -> None:
        Path(name).chmod(stat.S_IWRITE)
        function(name)

    if long.is_dir():
        shutil.rmtree(long, onexc=writable_again)
    else:
        try:
            long.unlink()
        except PermissionError:
            long.chmod(stat.S_IWRITE)
            long.unlink()


def retire(repository: Path, package: str, *, act: bool) -> None:
    """Move a guarded worktree and what sits beside it to .local/wt-retired, keeping its branch:
    whatever the guards can't see (an object store another repository borrows, an NTFS stream)
    can still be taken back until `purge` removes it."""
    root = worktree_root(repository)
    tree, beside, size = retirement(repository, root, package)
    retired = root.parent / RETIRED_FOLDER
    names = [f"{package}{suffix}" for suffix in ("", *BESIDE, RETIRED_MARK)]
    if any(os.path.lexists(retired / name) for name in names):
        message = f"{package} is retired already: `just wt purge` it first"
        raise Refused(message)
    if os.path.lexists(retired) and is_link(retired):
        message = f"{retired} is a link a later delete could follow"
        raise Refused(message)
    moved = ", ".join(map(str, [tree, *beside]))
    if not act:
        print(  # noqa: T201
            f"Would move {moved} to {retired}, keeping branch wt/{package}: {size / 2**30:.2f} GiB."
        )
        print("Dry run: `just wt retire <package> --yes` acts.")  # noqa: T201
        return
    retired.mkdir(exist_ok=True)
    try:
        git(repository, "worktree", "move", str(tree), str(retired / package))
        for path in beside:
            path.rename(retired / path.name)
    except (OSError, subprocess.CalledProcessError) as error:
        message = f"stopped part way through ({error}); see where {moved} are now"
        raise Refused(message) from error
    today = datetime.datetime.now(tz=datetime.UTC).date()
    (retired / f"{package}{RETIRED_MARK}").write_text(f"{today.isoformat()}\n", encoding="utf-8")
    print(f"Moved {moved} to {retired}; `just wt purge` removes them after the retention.")  # noqa: T201


def remove_all(repository: Path, tree: Path, beside: list[Path], package: str) -> None:
    """Remove the tree, what sits beside it, its registration and its branch."""
    targets = ", ".join(map(str, [tree, *beside]))
    try:
        # What sits beside first, so a stop leaves a worktree a second run can remove.
        for path in beside:
            remove(path)
        for entry in tree.iterdir():
            if entry.name != ".git":
                remove(entry)
        # Only this worktree's registration goes; `git worktree prune` would touch others'.
        git(repository, "worktree", "remove", "--force", str(tree))
        git(repository, "branch", "-D", f"wt/{package}")
    except (OSError, subprocess.CalledProcessError) as error:
        message = (
            f"stopped part way through ({error}); see what is left of {targets} and wt/{package}"
        )
        raise Refused(message) from error


def purge(repository: Path, days: int, *, act: bool) -> None:
    """Remove what was retired at least `days` ago, after the same guards again, so nothing a
    retired worktree gained since is lost; list what stays and why."""
    retired = worktree_root(repository).parent / RETIRED_FOLDER
    today = datetime.datetime.now(tz=datetime.UTC).date()
    marks = sorted(retired.glob(f"*{RETIRED_MARK}")) if retired.is_dir() else []
    for mark in marks:
        package = mark.name.removesuffix(RETIRED_MARK)
        retired_on = datetime.date.fromisoformat(mark.read_text(encoding="utf-8").strip())
        if (today - retired_on).days < days:
            print(f"{package}: kept until {retired_on + datetime.timedelta(days=days)}")  # noqa: T201
            continue
        try:
            tree, beside, size = retirement(repository, retired, package)
            if act:
                remove_all(repository, tree, [*beside, mark], package)
        except Refused as refusal:
            print(f"{package}: kept: {refusal}")  # noqa: T201
            continue
        verb = "removed" if act else "would remove"
        print(f"{package}: {verb}, with branch wt/{package}: {size / 2**30:.2f} GiB")  # noqa: T201
    if not act and marks:
        print("Dry run: `just wt purge --yes` acts.")  # noqa: T201


def listing(repository: Path, *, stale_only: bool) -> None:
    root = worktree_root(repository)
    today = datetime.datetime.now(tz=datetime.UTC).date()
    for tree, registration in sorted(worktrees(repository).items()):
        branch = registration.branch
        if tree.parent != root or not branch.startswith("refs/heads/wt/"):
            continue
        owner_file = root / f"{tree.name}.owner.toml"
        expires = expiry(owner_file) if owner_file.is_file() else "no owner file"
        notes = [
            note
            for note, applies in (
                ("merged", merged(repository, branch.removeprefix("refs/heads/"))),
                ("expired", isinstance(expires, datetime.date) and expires < today),
                (str(expires), isinstance(expires, str)),
                ("locked", registration.locked),
            )
            if applies
        ]
        if notes or not stale_only:
            date = expires if isinstance(expires, datetime.date) else "-"
            print(f"{tree.name}: {', '.join(notes) or 'active'} (expires {date})")  # noqa: T201


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    made = commands.add_parser(
        "new", help="make a package worktree from origin/v2, installing nothing"
    )
    made.add_argument("package")
    made.add_argument("--owner", required=True, help="who works in it, by thread")
    made.add_argument("--expires", required=True, type=datetime.date.fromisoformat)
    retired = commands.add_parser(
        "retire", help="move a merged, clean package worktree to .local/wt-retired"
    )
    retired.add_argument("package")
    retired.add_argument("--yes", action="store_true", help="act; without it, a dry run")
    purged = commands.add_parser("purge", help="remove what was retired before the retention")
    purged.add_argument(
        "--days",
        type=int,
        default=RETENTION_DAYS,
        help="the retention in days (default %(default)s)",
    )
    purged.add_argument("--yes", action="store_true", help="act; without it, a dry run")
    listed = commands.add_parser("list", help="the package worktrees and what retiring needs")
    listed.add_argument(
        "--stale", action="store_true", help="only merged, expired or ownerless ones"
    )
    options = parser.parse_args(arguments)
    if CONTROL.search(getattr(options, "owner", "")):
        parser.error("--owner is one line of text")
    if getattr(options, "package", "") and not PACKAGE_NAME.fullmatch(options.package):
        parser.error(f"a package name is lower-case letters, digits and dashes: {options.package}")
    try:
        if options.command == "new":
            new(REPOSITORY, options.package, options.owner, options.expires)
        elif options.command == "retire":
            retire(REPOSITORY, options.package, act=options.yes)
        elif options.command == "purge":
            purge(REPOSITORY, options.days, act=options.yes)
        else:
            listing(REPOSITORY, stale_only=options.stale)
    except Refused as refusal:
        print(f"Refused: {refusal}", file=sys.stderr)  # noqa: T201
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
