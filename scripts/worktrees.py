"""`just wt`: one owner for a package worktree's life (BV-11), replacing cleanup-worktrees.ps1.

A package worktree is `.local/wt/<package>` beside the shared checkout (the worktree on branch v2),
on branch `wt/<package>`, with `<package>.owner.toml` beside it. `retire` moves one to
`.local/wt-retired`, keeping its branch, only when nothing in it can be lost (worktree_guards.py);
`purge` removes what was retired before the retention, after the same guards again, so what they
can't see stays recoverable until then. Every `new` and `retire --yes` purges one package that is
due on its way, so nobody has to run `purge`. A mark beside each retired tree names its stage and
date; a retire or purge that stops part way leaves its stage for the same command to finish, a
purge under the same guards. Both are dry runs unless --yes.

  worktrees.py new <package> --owner TEXT --expires YYYY-MM-DD
  worktrees.py retire <package> [--yes]
  worktrees.py purge [--days N] [--finish PACKAGE] [--yes]
  worktrees.py list [--stale]
"""

from __future__ import annotations

import argparse
import datetime
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Final

from gate_runner.levels import INTEGRATION_REF
from worktree_guards import (
    BESIDE,
    Refused,
    beside_of,
    git,
    is_link,
    merged,
    refuse_links,
    registered_here,
    retirement,
    scan,
    succeeds,
    worktree_root,
    worktrees,
)

if TYPE_CHECKING:
    from collections.abc import Callable

__all__ = ["RETENTION_DAYS", "Refused", "listing", "new", "purge", "retire"]

REPOSITORY: Final = Path(__file__).resolve().parents[1]
# No dots: a package can't be named like another's `.logs` or `.scratch` beside it.
PACKAGE_NAME: Final = re.compile(r"[a-z0-9][a-z0-9-]*")
ISO_DATE: Final = re.compile(r"\d{4}-\d{2}-\d{2}")
CONTROL: Final = re.compile(r"[\x00-\x1f\x7f]")
# Retired worktrees wait here, beside .local/wt, until a purge after the retention removes them.
# RETENTION_DAYS is the orchestrator's choice (30 Oct) and its one owner: `--days` defaults to it.
RETIRED_FOLDER: Final = "wt-retired"
RETIRED_MARK: Final = ".retired"
RETENTION_DAYS: Final = 7
# How many of what is left a `purge --finish` dry run names one by one.
FINISH_LISTED: Final = 50


class Stage(StrEnum):
    """A retired package's state, in its mark with the date it began."""

    RETIRING = "retiring"
    """Moving aside; if it stopped, `retire` finishes it."""
    RETIRED = "retired"
    """Aside; `purge` removes it once the retention has passed."""
    PURGING = "purging"
    """Being removed after its guards passed; if it stopped, `purge` finishes it."""


MARK_TEXT: Final = re.compile(r"(retiring|retired|purging) (\d{4}-\d{2}-\d{2})")


def today() -> datetime.date:
    return datetime.datetime.now(tz=datetime.UTC).date()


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
    later = "choose another name, or wait for its purge (`just wt purge` says when)"
    if succeeds(repository, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"):
        message = f"{branch} exists already: {package} may be retired; {later}"
        raise Refused(message)
    if os.path.lexists(root.parent / RETIRED_FOLDER / f"{package}{RETIRED_MARK}"):
        message = f"an earlier {package} is still retired: {later}"
        raise Refused(message)
    base = git(repository, "rev-parse", "--short", INTEGRATION_REF).strip()
    git(repository, "worktree", "add", "--quiet", "-b", branch, str(tree), INTEGRATION_REF)
    fields = {
        "owner": owner,
        "branch": branch,
        "base": f"{INTEGRATION_REF} at {base}",
        "created": today().isoformat(),
        "expires": expires.isoformat(),
    }
    owner_file = "".join(f"{key} = {toml_string(value)}\n" for key, value in fields.items())
    (root / f"{package}.owner.toml").write_text(owner_file, encoding="utf-8")
    print(f"Made {tree} on {branch} from {INTEGRATION_REF} at {base}; nothing installed.")  # noqa: T201


def read_mark(mark: Path) -> tuple[Stage, datetime.date] | None:
    """The mark's stage and date; None for a link, a folder, a file that can't be read or text
    `retire` didn't write, which is never shown."""
    try:
        if is_link(mark) or not mark.is_file():
            return None
        found = MARK_TEXT.fullmatch(mark.read_text(encoding="utf-8", errors="replace").strip())
        return (Stage(found[1]), datetime.date.fromisoformat(found[2])) if found else None
    except (OSError, ValueError):
        return None


def write_mark(mark: Path, stage: Stage, since: datetime.date) -> None:
    """Replace the mark whole: a write that fails leaves the stage it had. The draft is a new
    file under a random name beside it, never an existing one (a hard link could lead out)."""
    descriptor, name = tempfile.mkstemp(dir=mark.parent, prefix=f".{mark.name}.")
    draft = Path(name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(f"{stage} {since.isoformat()}\n")
        draft.replace(mark)
    finally:
        draft.unlink(missing_ok=True)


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
    can still be taken back until `purge` removes it. A retire that stopped is finished."""
    root = worktree_root(repository)
    retired = root.parent / RETIRED_FOLDER
    # Nothing is probed through a link, on a first retire and on one that finishes another.
    refuse_links([root.parent, root, retired])
    mark = retired / f"{package}{RETIRED_MARK}"
    stage = read_mark(mark) if os.path.lexists(mark) else None
    if os.path.lexists(mark) and (stage is None or stage[0] is not Stage.RETIRING):
        message = f"{package} is retired already: `just wt purge` removes it"
        raise Refused(message)
    tree, destination = root / package, retired / package
    if stage is None or os.path.lexists(tree):
        tree, beside, size = retirement(repository, root, package)
        moving = [tree, *beside]
    else:  # the tree moved before the retire stopped: what was beside it follows
        refuse_links([destination])
        if worktrees(repository).get(destination) is None:
            message = f"{package}'s tree is in neither {root} nor {retired}: `git worktree list`"
            raise Refused(message)
        moving, size = beside_of(root, package), 0
        refuse_links(moving)
    if taken := [
        str(retired / path.name) for path in moving if os.path.lexists(retired / path.name)
    ]:
        message = "already in .local/wt-retired:\n  " + "\n  ".join(taken)
        raise Refused(message)
    names = ", ".join(map(str, moving))
    if not act:
        print(  # noqa: T201
            f"Would move {names} to {retired}, keeping branch wt/{package}: {size / 2**30:.2f} GiB."
        )
        print("Dry run: `just wt retire <package> --yes` acts.")  # noqa: T201
        return
    finish = f"`just wt retire {package} --yes` finishes it"
    try:
        retired.mkdir(exist_ok=True)
        write_mark(mark, Stage.RETIRING, today())
        for path in moving:
            if path == tree:
                git(repository, "worktree", "move", str(tree), str(destination))
            else:
                path.rename(retired / path.name)
        registration = worktrees(repository).get(destination)
        if registration is None or registration.branch != f"refs/heads/wt/{package}":
            message = f"{destination} is no registered worktree on wt/{package} after the move"
            raise Refused(message)
        # The retention counts from the day the retire finished.
        write_mark(mark, Stage.RETIRED, today())
    except (OSError, subprocess.CalledProcessError) as error:
        message = f"stopped part way through ({error}); {finish}"
        raise Refused(message) from error
    print(f"Moved {names} to {retired}; `just wt purge` removes them after the retention.")  # noqa: T201


def remove_all(repository: Path, tree: Path, beside: list[Path], package: str) -> None:
    """Remove what is left of the tree, what sits beside it, its registration and its branch."""
    # What sits beside first, then the tree's contents, so `.git` keeps it registered to last.
    for path in beside:
        remove(path)
    if tree.is_dir():
        for entry in tree.iterdir():
            if entry.name != ".git":
                remove(entry)
    # Only this worktree's registration goes; `git worktree prune` would touch others'.
    if tree in worktrees(repository):
        git(repository, "worktree", "remove", "--force", str(tree))
    if succeeds(repository, "rev-parse", "--verify", "--quiet", f"refs/heads/wt/{package}"):
        git(repository, "branch", "-D", f"wt/{package}")


def kept_as_it_is(stage: tuple[Stage, datetime.date] | None, package: str, days: int) -> str | None:
    """A purge's line for a package it leaves as it is without looking at it; None when due, as a
    purge that stopped part way always is."""
    if stage is None:
        return "kept: its mark is not one `retire` writes"
    if stage[0] is Stage.RETIRING:
        return f"kept: its retire stopped part way; `just wt retire {package} --yes` finishes it"
    due = stage[1] + datetime.timedelta(days=days)
    return f"kept until {due}" if stage[0] is Stage.RETIRED and today() < due else None


def purge_one(repository: Path, retired: Path, package: str, days: int, *, act: bool) -> str:
    """What happens to one retired package, as one line. A purge that stopped part way is
    finished after the same guards again."""
    mark = retired / f"{package}{RETIRED_MARK}"
    stage = read_mark(mark) if PACKAGE_NAME.fullmatch(package) else None
    kept = kept_as_it_is(stage, package, days)
    if kept is not None or stage is None:
        return kept or ""
    stopped = stage[0] is Stage.PURGING
    try:
        tree, beside, size = retirement(repository, retired, package, purge_stopped=stopped)
    except (Refused, OSError, subprocess.CalledProcessError) as error:
        # A guard that can't be checked keeps the package as a refusal does.
        return f"kept: {error}" + (f" (`just wt purge --finish {package}`)" if stopped else "")
    removal = f"with branch wt/{package}: {size / 2**30:.2f} GiB"
    if not act:
        return f"would {'finish its stopped purge' if stopped else 'remove'}, {removal}"
    try:
        write_mark(mark, Stage.PURGING, stage[1])
    except OSError as error:
        return f"kept: its mark couldn't be written ({error}); nothing was removed, so purge again"
    try:
        remove_all(repository, tree, beside, package)
        remove(mark)  # last, so a stop leaves it at `purging`
    except (OSError, subprocess.CalledProcessError) as error:
        return f"kept: stopped part way through ({error}); the next purge finishes it"
    return f"{'finished its stopped purge' if stopped else 'removed'}, {removal}"


def finish(repository: Path, package: str, *, act: bool) -> None:
    """A purge of one package that stopped part way, finished as any purge finishes it; a dry run
    also lists what is left."""
    retired = worktree_root(repository).parent / RETIRED_FOLDER
    tree, mark = retired / package, retired / f"{package}{RETIRED_MARK}"
    refuse_links([retired.parent, retired, tree, mark])
    stage = read_mark(mark) if os.path.lexists(mark) else None
    if stage is None or stage[0] is not Stage.PURGING:
        message = f"{package} has no purge that stopped part way"
        raise Refused(message)
    verdict = purge_one(repository, retired, package, 0, act=act)
    print(f"{package}: {verdict}")  # noqa: T201
    if not act:
        left_behind(repository, retired, package, kept=verdict.startswith("kept"))


def left_behind(repository: Path, retired: Path, package: str, *, kept: bool) -> None:
    """What a stopped purge left, for a look, and the commands that remove it by hand when the
    guards keep it."""
    tree, mark = retired / package, retired / f"{package}{RETIRED_MARK}"
    beside = beside_of(retired, package)
    refuse_links(beside)
    contents = scan(repository, tree, beside)
    print(  # noqa: T201
        f"What is left of {package}: {len(contents.files)} files, {contents.size / 2**30:.2f} GiB."
    )
    for file in contents.files[:FINISH_LISTED]:
        print(f"  {Path(file).relative_to(retired)}")  # noqa: T201
    if len(contents.files) > FINISH_LISTED:
        print(f"  ... and {len(contents.files) - FINISH_LISTED} more files")  # noqa: T201
    for hazard in contents.found:
        print(f"Look before deleting, {hazard}")  # noqa: T201
    registered = tree in worktrees(repository)
    if registered and registered_here(repository, tree) and not contents.found:
        status = git(tree, "status", "--porcelain=v1", "--untracked-files=all")
        print("git status of the tree (staged, changed and untracked files):")  # noqa: T201
        print("\n".join(f"  {line}" for line in status.splitlines()) or "  clean")  # noqa: T201
    elif registered:
        # Git in the tree would read through whatever its `.git` names (4b Sol r6 R6-1).
        print("git status of the tree: not read, its `.git` isn't safely this worktree's own")  # noqa: T201
    branch = f"refs/heads/wt/{package}"
    has_branch = succeeds(repository, "rev-parse", "--verify", "--quiet", branch)
    if has_branch:
        landed = merged(repository, branch)
        print(  # noqa: T201
            f"Branch wt/{package}: {'merged into' if landed else 'has changes'} {INTEGRATION_REF}"
        )
    if not kept:
        print(f"Dry run: `just wt purge --finish {package} --yes` finishes it.")  # noqa: T201
        return
    print("The guards keep it; to remove it by hand, after that look:")  # noqa: T201
    for path in (tree, *beside):
        if os.path.lexists(path):
            print(f"  {removal_command(path)}")  # noqa: T201
    git_c = f"git -C {quoted(str(repository))}"
    if registered:
        print(f"  {git_c} worktree remove --force {quoted(str(tree))}")  # noqa: T201
    if has_branch:
        print(f"  {git_c} branch -D wt/{package}")  # noqa: T201
    print(f"  {removal_command(mark)}")  # noqa: T201


def quoted(text: str) -> str:
    """One argument for the shell a person here types into: PowerShell on Windows, else sh."""
    if sys.platform == "win32":
        argument = "'" + text.replace("'", "''") + "'"
    else:
        argument = shlex.quote(text)
    return argument


def removal_command(path: Path) -> str:
    """The command a person runs to remove one path, long paths included on Windows."""
    if sys.platform == "win32":
        command = f"Remove-Item -LiteralPath {quoted('\\\\?\\' + str(path))} -Recurse -Force"
    else:
        command = f"rm -rf -- {quoted(str(path))}"
    return command


def purge(repository: Path, days: int, *, act: bool, on_the_way: bool = False) -> None:
    """Remove what was retired at least `days` ago, after the same guards again, so nothing a
    retired worktree gained since is lost; list what stays and why. `on_the_way`, as `new` and
    `retire` run it: one package at most, so the step stays short (about 40 s for a worktree with
    its installs, the 30 Oct sweep), and nothing named that only waits for its date."""
    root = worktree_root(repository)
    retired = root.parent / RETIRED_FOLDER
    refuse_links([root.parent, retired])
    if not retired.is_dir():
        return
    names = sorted(path.name for path in retired.iterdir())
    marks = [name for name in names if name.endswith(RETIRED_MARK)]
    for name in marks:
        package = name.removesuffix(RETIRED_MARK)
        line = purge_one(repository, retired, package, days, act=act)
        if not (on_the_way and line.startswith("kept until")):
            print(f"{package}: {line}")  # noqa: T201
        if on_the_way and line.startswith(("removed", "finished")):
            break
    # A mark write that was killed leaves its draft (`.<mark>.<random>`); a person removes it.
    for name in (name for name in names if name.startswith(".") and f"{RETIRED_MARK}." in name):
        print(f"{name}: a draft an interrupted mark write left; look, then remove it by hand")  # noqa: T201
    if not act and marks:
        print("Dry run: `just wt purge --yes` acts.")  # noqa: T201


def listing(repository: Path, *, stale_only: bool) -> None:
    root = worktree_root(repository)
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
                ("expired", isinstance(expires, datetime.date) and expires < today()),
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
    purged.add_argument(
        "--finish",
        metavar="PACKAGE",
        help="what a stopped purge of PACKAGE left and whether its guards hold; --yes finishes it",
    )
    purged.add_argument("--yes", action="store_true", help="act; without it, a dry run")
    listed = commands.add_parser("list", help="the package worktrees and what retiring needs")
    listed.add_argument(
        "--stale", action="store_true", help="only merged, expired or ownerless ones"
    )
    options = parser.parse_args(arguments)
    if CONTROL.search(getattr(options, "owner", "")):
        parser.error("--owner is one line of text")
    named = getattr(options, "package", "") or getattr(options, "finish", "") or ""
    if named and not PACKAGE_NAME.fullmatch(named):
        parser.error(f"a package name is lower-case letters, digits and dashes: {named}")
    try:
        if options.command == "new":
            new(REPOSITORY, options.package, options.owner, options.expires)
        elif options.command == "retire":
            retire(REPOSITORY, options.package, act=options.yes)
        elif options.command == "purge" and options.finish:
            finish(REPOSITORY, options.finish, act=options.yes)
        elif options.command == "purge":
            purge(REPOSITORY, options.days, act=options.yes)
        else:
            listing(REPOSITORY, stale_only=options.stale)
    except Refused as refusal:
        print(f"Refused: {refusal}", file=sys.stderr)  # noqa: T201
        return 1
    # The lifecycle's own steps purge, so nobody has to (Johannes, 30 Oct); a purge that can't
    # run keeps everything and doesn't undo the step.
    if options.command == "new" or (options.command == "retire" and options.yes):
        try:
            purge(REPOSITORY, RETENTION_DAYS, act=True, on_the_way=True)
        except (Refused, OSError, subprocess.CalledProcessError) as error:
            print(f"Purge kept everything: {error}", file=sys.stderr)  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
