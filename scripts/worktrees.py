"""`just wt`: one owner for a package worktree's life (BV-11), replacing cleanup-worktrees.ps1.

A package worktree is `.local/wt/<package>` beside the shared checkout (the worktree on branch v2),
on branch `wt/<package>`, with `<package>.owner.toml` beside it. `retire` removes one only when
nothing in it can be lost: its branch adds nothing to origin/v2 (merged by content), its tree has
no changes or untracked files and nothing ignored but build folders, and nothing in it or beside
it is a reparse point a delete could follow. It is a dry run unless --yes.

  worktrees.py new <package> --owner TEXT --expires YYYY-MM-DD
  worktrees.py retire <package> [--yes]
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
from pathlib import Path
from typing import TYPE_CHECKING, Final

from gate_runner.levels import INTEGRATION_REF

if TYPE_CHECKING:
    from collections.abc import Callable

REPOSITORY: Final = Path(__file__).resolve().parents[1]
SHARED_BRANCH: Final = "refs/heads/v2"
PACKAGE_NAME: Final = re.compile(r"[a-z0-9][a-z0-9.-]*")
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


class Refused(Exception):  # noqa: N818 - the refusal is the message
    """Why a worktree is not made or retired."""


def git(repository: Path, *arguments: str) -> str:
    return subprocess.run(  # noqa: S603 - fixed git argv
        ["git", "-C", str(repository), *arguments],  # noqa: S607
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout


def worktrees(repository: Path) -> dict[Path, str]:
    """Each registered worktree's path and its branch ref ("" when detached)."""
    found: dict[Path, str] = {}
    path: Path | None = None
    for line in git(repository, "worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            path = Path(line.removeprefix("worktree ")).resolve()
            found[path] = ""
        elif line.startswith("branch ") and path is not None:
            found[path] = line.removeprefix("branch ")
    return found


def worktree_root(repository: Path) -> Path:
    """`.local/wt` beside the shared checkout, the worktree on branch v2."""
    for path, branch in worktrees(repository).items():
        if branch == SHARED_BRANCH:
            return path.parent / ".local" / "wt"
    message = "no worktree is on branch v2, so .local/wt has no place"
    raise Refused(message)


def merged(repository: Path, branch: str) -> bool:
    """True when merging the branch into origin/v2 changes nothing: merged by content."""
    result = subprocess.run(  # noqa: S603
        ["git", "-C", str(repository), "merge-tree", "--write-tree", INTEGRATION_REF, branch],  # noqa: S607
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
    if tree.exists() or (root / f"{package}.owner.toml").exists():
        message = f"{tree} or its owner file exists already"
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


def reparse_points_and_size(paths: list[Path]) -> tuple[list[str], int]:
    """Every entry a delete could follow out of these paths, and the bytes they hold otherwise."""
    found, size, stack = [], 0, list(paths)
    while stack:
        current = stack.pop()
        with os.scandir(current) as entries:
            for entry in entries:
                info = entry.stat(follow_symlinks=False)
                attributes = getattr(info, "st_file_attributes", 0)
                if entry.is_symlink() or attributes & getattr(
                    stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0
                ):
                    found.append(entry.path)
                elif entry.is_dir(follow_symlinks=False):
                    stack.append(Path(entry.path))
                else:
                    size += info.st_size
    return found, size


def retirement(repository: Path, package: str) -> tuple[Path, list[Path], int]:
    """The tree, what beside it goes too, and their size, once every guard has passed."""
    root = worktree_root(repository)
    tree, branch = (root / package).resolve(), f"wt/{package}"
    if worktrees(repository).get(tree) != f"refs/heads/{branch}":
        message = f"{tree} is no registered worktree on {branch}"
        raise Refused(message)
    if not merged(repository, branch):
        message = (
            f"{branch} adds changes {INTEGRATION_REF} lacks (fetch first if it was just pushed)"
        )
        raise Refused(message)
    status = git(tree, "status", "--porcelain=v1", "--ignored=matching", "--untracked-files=all")
    kept = [
        line
        for line in status.splitlines()
        if not (line.startswith("!! ") and Path(line[3:].rstrip("/")).name in BUILD_FOLDERS)
    ]
    if kept:
        message = "changes, untracked or ignored files outside build folders:\n  " + "\n  ".join(
            kept
        )
        raise Refused(message)
    beside = [
        root / f"{package}{suffix}" for suffix in BESIDE if (root / f"{package}{suffix}").exists()
    ]
    if Path.cwd().resolve().is_relative_to(tree):
        message = f"the working directory is inside {tree}"
        raise Refused(message)
    found, size = reparse_points_and_size([tree, *(path for path in beside if path.is_dir())])
    if found:
        message = "reparse points a delete could follow:\n  " + "\n  ".join(found[:10])
        raise Refused(message)
    return tree, beside, size + sum(path.stat().st_size for path in beside if path.is_file())


def remove(path: Path) -> None:
    """Remove a folder or file, long paths and read-only files included."""
    long = Path("\\\\?\\" + str(path)) if sys.platform == "win32" else path

    def writable_again(function: Callable[[str], object], name: str, _error: BaseException) -> None:
        Path(name).chmod(stat.S_IWRITE)
        function(name)

    if long.is_dir():
        shutil.rmtree(long, onexc=writable_again)
    else:
        long.unlink()


def retire(repository: Path, package: str, *, act: bool) -> None:
    tree, beside, size = retirement(repository, package)
    targets = [tree, *beside]
    verb = "Removed" if act else "Would remove"
    if act:
        for target in targets:
            remove(target)
        git(repository, "worktree", "prune")
        git(repository, "branch", "-D", f"wt/{package}")
    print(f"{verb} {', '.join(map(str, targets))} and branch wt/{package}: {size / 2**30:.2f} GiB.")  # noqa: T201
    if not act:
        print("Dry run: `just wt retire <package> --yes` acts.")  # noqa: T201


def listing(repository: Path, *, stale_only: bool) -> None:
    root = worktree_root(repository)
    today = datetime.datetime.now(tz=datetime.UTC).date()
    for tree, branch in sorted(worktrees(repository).items()):
        if tree.parent != root.resolve() or not branch.startswith("refs/heads/wt/"):
            continue
        owner_file = root / f"{tree.name}.owner.toml"
        expires = expiry(owner_file) if owner_file.is_file() else "no owner file"
        notes = [
            note
            for note, applies in (
                ("merged", merged(repository, branch.removeprefix("refs/heads/"))),
                ("expired", isinstance(expires, datetime.date) and expires < today),
                (str(expires), isinstance(expires, str)),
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
    retired = commands.add_parser("retire", help="remove a merged, clean package worktree")
    retired.add_argument("package")
    retired.add_argument("--yes", action="store_true", help="act; without it, a dry run")
    listed = commands.add_parser("list", help="the package worktrees and what retiring needs")
    listed.add_argument(
        "--stale", action="store_true", help="only merged, expired or ownerless ones"
    )
    options = parser.parse_args(arguments)
    if CONTROL.search(getattr(options, "owner", "")):
        parser.error("--owner is one line of text")
    if getattr(options, "package", "") and not PACKAGE_NAME.fullmatch(options.package):
        parser.error(
            f"a package name is lower-case letters, digits, dots and dashes: {options.package}"
        )
    try:
        if options.command == "new":
            new(REPOSITORY, options.package, options.owner, options.expires)
        elif options.command == "retire":
            retire(REPOSITORY, options.package, act=options.yes)
        else:
            listing(REPOSITORY, stale_only=options.stale)
    except Refused as refusal:
        print(f"Refused: {refusal}", file=sys.stderr)  # noqa: T201
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
