"""`just wt`: one owner for a package worktree's life (BV-11), replacing cleanup-worktrees.ps1.

A package worktree is `.local/wt/<package>` beside the shared checkout (the worktree on branch v2),
on branch `wt/<package>`, with `<package>.owner.toml` beside it. `retire` has Lords Command take
back its own copies (worktree_lords.py) once the guards pass without them, and moves the tree to
`.local/wt-retired`, keeping its branch, only when nothing in it can be lost and no link in another
worktree leads into it (worktree_guards.py; a link inside a nested install,
`node_modules/a/node_modules/x`, isn't searched: `npm link` writes no deeper). A commit only a
reflog keeps on purpose, such as a red check, passes as a `[[proofs]]` table in the owner file,
with its full `commit` and a `reason`. `purge` removes what was retired before the retention,
after the same guards again, so what they
can't see stays recoverable until then. Every `new` and `retire --yes` also retires one package
merged and past its owner file's date, and purges one that is due, so nobody has to run either
(`on_the_way`), trying only within a short budget. A mark beside each retired tree names its stage
and date; a retire or purge that stops part way leaves its stage for the same command to finish
under the same guards, a purge also for the next step on the way. One command runs at a time
(`acting`), so a purge that stopped is never one still running. Both are dry runs unless --yes.

  worktrees.py new <package> --owner TEXT --expires YYYY-MM-DD
  worktrees.py retire <package> [--yes]
  worktrees.py purge [--days N] [--finish PACKAGE] [--yes]
  worktrees.py list [--stale]
"""

from __future__ import annotations

import argparse
import datetime
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from random import shuffle
from typing import TYPE_CHECKING, Final

import worktree_lords
from gate_runner.levels import INTEGRATION_REF
from worktree_guards import (
    BESIDE,
    Refused,
    git,
    ignored,
    merged,
    refuse_links,
    retirement,
    succeeds,
    worktree_root,
    worktrees,
)
from worktree_leftovers import left_behind
from worktree_listing import expiry, listing, packages, today
from worktree_lock import acting
from worktree_marks import RETIRED_MARK, Stage, marked, read_mark, write_mark

if TYPE_CHECKING:
    from collections.abc import Callable

__all__ = ["RETENTION_DAYS", "Refused", "listing", "new", "purge", "retire"]

REPOSITORY: Final = Path(__file__).resolve().parents[1]
# No dots: a package can't be named like another's `.logs` or `.scratch` beside it.
PACKAGE_NAME: Final = re.compile(r"[a-z0-9][a-z0-9-]*")
CONTROL: Final = re.compile(r"[\x00-\x1f\x7f]")
# Retired worktrees wait here, beside .local/wt, until a purge after the retention removes them.
# RETENTION_DAYS is the orchestrator's choice (30 Oct) and its one owner: `--days` defaults to it.
RETIRED_FOLDER: Final = "wt-retired"
RETENTION_DAYS: Final = 7
# Git's rules for a tree, removed after its other files, so what they ignore never looks new.
GIT_RULES: Final = (".gitignore", ".gitattributes")
# Beside .local/wt: held by one `just wt` command at a time (worktree_lock.py).
LOCK_FILE: Final = "wt.lock"
# How long a command waits for another's to end before it refuses.
LOCK_WAIT_SECONDS: Final = 600
# How long each part of a step's housekeeping (`on_the_way`), its retire and its purge, begins new
# tries; one begun runs to its end. On 17 Nov a `wt new` was usable after 45 s and spent 17 to 30
# min more on it.
ON_THE_WAY_SECONDS: Final = 30


def toml_string(value: str) -> str:
    """A TOML basic string; `main` refuses control characters in what goes into one."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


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
    # Owner notes and logs written into a tree stopped every retire of batch 3 (30 Oct).
    print(  # noqa: T201
        f"Its owner file is {package}.owner.toml beside it. Notes, scratch and logs go in"
        f" {package}.scratch or {package}.logs beside it, which retire moves along; a file of"
        " yours left inside the tree, ignored or not, stops its retire."
    )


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


def refuse_occupied(retired: Path, moving: list[Path]) -> None:
    """Refuse while something sits in .local/wt-retired where what moves would go."""
    if taken := [
        str(retired / path.name) for path in moving if os.path.lexists(retired / path.name)
    ]:
        message = "already in .local/wt-retired:\n  " + "\n  ".join(taken)
        raise Refused(message)


def guarded(
    repository: Path, root: Path, package: str, *, act: bool, automatic: bool = False
) -> tuple[Path, list[Path], int]:
    """The tree in `root`, what beside it goes too, and their size, once every guard has passed
    on the tree as Lords would leave it and, to act, once Lords took back its own copies and the
    guards passed again right before the move. It runs while the tree is in .local/wt, the only
    place Lords takes it from (worktree_lords.py). Lords acts only after the first guards, so a
    refused retire changes nothing, also on its way through another agent's tree (`on_the_way`);
    an `automatic` one reads the owner file again right before Lords acts and before the move."""
    tree = root / package
    refuse_links([tree])  # Lords is never pointed through a link
    taken = worktree_lords.take_back(tree, apply=False)
    if taken and not act:
        print(f"Lords would take back {', '.join(sorted(taken))} first.")  # noqa: T201
    checked = retirement(repository, root, package, set_aside=taken)
    refuse_occupied(root.parent / RETIRED_FOLDER, [checked[0], *checked[1]])  # Sol r1 S1
    if not act:
        return checked
    if automatic:
        refuse_unless_due(root, package)  # renewed while the guards ran: nothing is taken back
    worktree_lords.take_back(tree, apply=True)
    # Lords' exit 0 is its ledger at that moment (its Q3 T9): the guards see what it left.
    try:
        checked = retirement(repository, root, package)
        refuse_occupied(root.parent / RETIRED_FOLDER, [checked[0], *checked[1]])
        if automatic:
            refuse_unless_due(root, package)  # the last read, right before the move
    except Refused as refusal:  # what keeps the tree once Lords took its copies back
        again = f"lords sync --repo {worktree_lords.REPOSITORY} --place {tree} --apply"
        message = f"{refusal}\n(Lords took back its copies just before: `{again}` puts them back)"
        raise Refused(message) from refusal
    return checked


def refuse_unless_due(root: Path, package: str, *, stopped: bool = False) -> None:
    """Refuse an automatic retire of a package whose retire stopped part way, since its owner may
    have worked on since (orchestrator, 19 Nov), or one whose owner file's date no longer passed."""
    if stopped:
        message = f"its retire stopped part way; `just wt retire {package}` shows what is left"
        raise Refused(message)
    owner_file = root / f"{package}.owner.toml"
    expires = expiry(owner_file) if owner_file.is_file() else "no owner file"
    if not (isinstance(expires, datetime.date) and expires < today()):
        message = f"no longer expired: its owner file says {expires}"
        raise Refused(message)


def retire(repository: Path, package: str, *, act: bool, automatic: bool = False) -> None:
    """Move a guarded worktree and what sits beside it to .local/wt-retired, keeping its branch:
    whatever the guards can't see (an object store another repository borrows, an NTFS stream)
    can still be taken back until `purge` removes it. A retire that stopped is finished.
    `automatic`, as on a step's way: only an expired package, never one whose retire stopped."""
    root = worktree_root(repository)
    retired = root.parent / RETIRED_FOLDER
    # Nothing is probed through a link, on a first retire and on one that finishes another.
    refuse_links([root.parent, root, retired])
    mark = retired / f"{package}{RETIRED_MARK}"
    stage = read_mark(mark) if os.path.lexists(mark) else None
    if os.path.lexists(mark) and (stage is None or stage[0] is not Stage.RETIRING):
        message = f"{package} is retired already: `just wt purge` removes it"
        raise Refused(message)
    if automatic:
        refuse_unless_due(root, package, stopped=stage is not None)
    # An explicit retire, or its resume, is a person's decision for this package: its owner file's
    # date isn't asked; the guards protect what could be lost (orchestrator, 19 Nov).
    tree, destination = root / package, retired / package
    if stage is None or os.path.lexists(tree):
        tree, beside, size = guarded(repository, root, package, act=act, automatic=automatic)
        moving = [tree, *beside]
    else:  # the tree moved before the retire stopped: every guard a retire runs, where it is now
        refuse_links([destination])
        if worktrees(repository).get(destination) is None:
            message = f"{package}'s tree is in neither {root} nor {retired}: `git worktree list`"
            raise Refused(message)
        _, moving, size = retirement(repository, root, package, at=retired)
        refuse_occupied(retired, moving)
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
    """Remove what is left of the tree, what sits beside it, its registration and its branch, in
    an order that lets the guards check again wherever it stops (Sol r1 S1): what sits beside;
    what git ignores in the tree, while the rules that ignore it stand; the tracked files, git's
    rules last; `.git` keeps it registered to the end. A stop leaves only tracked files missing."""
    for path in beside:
        remove(path)
    if tree.is_dir():
        for name in ignored(tree):
            remove(tree / name)
        for entry in sorted(tree.iterdir(), key=lambda entry: entry.name in GIT_RULES):
            if entry.name != ".git":
                remove(entry)
    # Only this worktree's registration goes; `git worktree prune` would touch others'.
    if tree in worktrees(repository):
        git(repository, "worktree", "remove", "--force", str(tree))
    if succeeds(repository, "rev-parse", "--verify", "--quiet", f"refs/heads/wt/{package}"):
        git(repository, "branch", "-D", f"wt/{package}")


@dataclass(frozen=True, slots=True)
class Purged:
    """What a purge did with one retired package."""

    line: str
    began: bool = False
    """A removal began, however it ended: a purge on a step's way does one (Sol r1 S3)."""
    waiting: bool = False
    """Only its date keeps it."""


def kept_as_it_is(
    stage: tuple[Stage, datetime.date] | None, package: str, days: int
) -> Purged | None:
    """A purge's outcome for a package it leaves as it is without looking at it; None when due, as
    a purge that stopped part way always is."""
    if stage is None:
        return Purged("kept: its mark is not one `retire` writes")
    if stage[0] is Stage.RETIRING:
        return Purged(
            f"kept: its retire stopped part way; `just wt retire {package}` shows what is left,"
            " and with --yes finishes it under its guards"
        )
    due = stage[1] + datetime.timedelta(days=days)
    if stage[0] is Stage.RETIRED and today() < due:
        return Purged(f"kept until {due}", waiting=True)
    return None


def purge_one(repository: Path, retired: Path, package: str, days: int, *, act: bool) -> Purged:
    """What happens to one retired package. A purge that stopped part way is finished after the
    same guards again."""
    mark = retired / f"{package}{RETIRED_MARK}"
    stage = read_mark(mark) if PACKAGE_NAME.fullmatch(package) else None
    kept = kept_as_it_is(stage, package, days)
    if kept is not None or stage is None:
        return kept or Purged("")
    stopped = stage[0] is Stage.PURGING
    try:
        tree, beside, size = retirement(repository, retired, package, purge_stopped=stopped)
    except (Refused, OSError, subprocess.CalledProcessError) as error:
        # A guard that can't be checked keeps the package as a refusal does.
        hint = f" (`just wt purge --finish {package}`)" if stopped else ""
        return Purged(f"kept: {error}{hint}")
    removal = f"with branch wt/{package}: {size / 2**30:.2f} GiB"
    if not act:
        return Purged(f"would {'finish its stopped purge' if stopped else 'remove'}, {removal}")
    try:
        write_mark(mark, Stage.PURGING, stage[1])
    except OSError as error:
        why = f"its mark couldn't be written ({error}); nothing was removed, so purge again"
        return Purged(f"kept: {why}")
    try:
        remove_all(repository, tree, beside, package)
        remove(mark)  # last, so a stop leaves it at `purging`
    except (OSError, subprocess.CalledProcessError) as error:
        why = f"stopped part way through ({error}); the next purge finishes it"
        return Purged(f"kept: {why}", began=True)
    return Purged(
        f"{'finished its stopped purge' if stopped else 'removed'}, {removal}", began=True
    )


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
    verdict = purge_one(repository, retired, package, 0, act=act).line
    print(f"{package}: {verdict}")  # noqa: T201
    if not act:
        left_behind(repository, retired, package, mark, kept=verdict.startswith("kept"))


def purge(
    repository: Path, days: int, *, act: bool, on_the_way: bool = False, deadline: float = math.inf
) -> None:
    """Remove what was retired at least `days` ago, after the same guards again, so nothing a
    retired worktree gained since is lost; list what stays and why. `on_the_way`, as `new` and
    `retire` run it: one package at most, so the step stays short (about 40 s for a worktree with
    its installs, the 30 Oct sweep), a purge that stopped first (`marked`), none begun after the
    `deadline`, and nothing named that only waits for its date."""
    root = worktree_root(repository)
    retired = root.parent / RETIRED_FOLDER
    refuse_links([root.parent, retired])
    if not retired.is_dir():
        return
    names = sorted(path.name for path in retired.iterdir())
    marks = (
        [package for package, _ in marked(retired)]
        if on_the_way
        else [name.removesuffix(RETIRED_MARK) for name in names if name.endswith(RETIRED_MARK)]
    )
    for looked, package in enumerate(marks):
        if time.monotonic() >= deadline:
            print(f"On the way: {len(marks) - looked} more retired packages wait.")  # noqa: T201
            break
        outcome = purge_one(repository, retired, package, days, act=act)
        if not (on_the_way and outcome.waiting):
            print(f"{package}: {outcome.line}")  # noqa: T201
        if on_the_way and outcome.began:
            break
    # A mark write that was killed leaves its draft (`.<mark>.<random>`); a person removes it.
    for name in (name for name in names if name.startswith(".") and f"{RETIRED_MARK}." in name):
        print(f"{name}: a draft an interrupted mark write left; look, then remove it by hand")  # noqa: T201
    if not act and marks:
        print("Dry run: `just wt purge --yes` acts.")  # noqa: T201


def retire_expired(repository: Path, deadline: float = math.inf) -> None:
    """Retire one package worktree whose branch is merged into origin/v2 and whose owner file's
    date has passed, under retire's guards: the step that used to be forgotten (79 worktrees
    swept on 30 Oct). Expired packages are tried in random order until the `deadline` (17 Nov:
    each `wt new` tried all 147, each refused, 11 s apiece); one kept is named with why. A retire
    that stopped part way is never finished here: the purge on the way names it (Sol, 18 Nov:
    its owner may have renewed it since)."""
    retired = worktree_root(repository).parent / RETIRED_FOLDER
    expired = [
        (tree, registration)
        for tree, registration, expires in packages(repository)
        if isinstance(expires, datetime.date) and expires < today()
    ]
    shuffle(expired)
    for tried, (tree, registration) in enumerate(expired):
        if time.monotonic() >= deadline:
            left = len(expired) - tried
            print(f"On the way: {left} more expired worktrees wait (`just wt list --stale`).")  # noqa: T201
            return
        if not PACKAGE_NAME.fullmatch(tree.name):
            continue
        if not merged(repository, registration.branch.removeprefix("refs/heads/")):
            continue
        mark = retired / f"{tree.name}{RETIRED_MARK}"
        stopped = os.path.lexists(mark)
        try:
            retire(repository, tree.name, act=True, automatic=True)
        except (Refused, OSError, subprocess.CalledProcessError) as error:
            print(f"{tree.name}: expired and merged, kept: {error}")  # noqa: T201
            # A move that began wrote its mark: the step's one retire, however it ended (r1 S2).
            if stopped or not os.path.lexists(mark):
                continue
        return


def on_the_way(repository: Path) -> None:
    """What every `new` and `retire --yes` also does, so nobody has to (Johannes, 30 Oct): retire
    one expired, merged package and purge one that is due, each beginning tries for at most
    ON_THE_WAY_SECONDS, so the step ends soon after its own work. Neither undoes the step."""
    try:
        retire_expired(repository, time.monotonic() + ON_THE_WAY_SECONDS)
        deadline = time.monotonic() + ON_THE_WAY_SECONDS
        purge(repository, RETENTION_DAYS, act=True, on_the_way=True, deadline=deadline)
    except (Refused, OSError, subprocess.CalledProcessError) as error:
        print(f"Kept on the way: {error}", file=sys.stderr)  # noqa: T201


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
    if options.command == "list":
        listing(REPOSITORY, stale_only=options.stale)
        return 0
    try:
        lock = worktree_root(REPOSITORY).parent / LOCK_FILE
        with acting(lock, wait_seconds=LOCK_WAIT_SECONDS):
            if options.command == "new":
                new(REPOSITORY, options.package, options.owner, options.expires)
            elif options.command == "retire":
                retire(REPOSITORY, options.package, act=options.yes)
            elif options.finish:
                finish(REPOSITORY, options.finish, act=options.yes)
            else:
                purge(REPOSITORY, options.days, act=options.yes)
            if options.command == "new" or (options.command == "retire" and options.yes):
                on_the_way(REPOSITORY)
    except Refused as refusal:
        print(f"Refused: {refusal}", file=sys.stderr)  # noqa: T201
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
