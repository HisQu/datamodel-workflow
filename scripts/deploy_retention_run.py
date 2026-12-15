"""`deploy_setup.py retain` (docs/deploy.md D-9): find each kind's entries, say what stays and
why, then what goes, and remove exactly that list when it is the approved one.

The run holds the installation's deploy.lock from the first look to the last removal; the update
holds the same lock for its whole run and hands it to the retention it calls (DEPLOY_LOCK_FD).
Before each code folder goes, `code` and `code.previous` are read again; a folder they now name
stops the run. Removal is one exact path at a time, re-checked against its kind's name inside its
kind's one folder; links are never followed. Standard library only.
"""

from __future__ import annotations

import contextlib
import gzip
import hashlib
import os
import shutil
import zlib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Final

from deploy_installation import BACKUP_FILES, BACKUP_NAME_FORMAT
from deploy_retention import (
    NAME_PATTERNS,
    Entry,
    Kind,
    KindSettings,
    Policy,
    Reason,
    RetentionRefused,
    always_restorable,
    decide,
    read_settings,
)
from file_lock import locked
from local_settings import write_atomically

if TYPE_CHECKING:
    import argparse
    from collections.abc import Callable, Iterator

    from deploy_installation import Installation

RUNNING_LINK: Final = "code"
PREVIOUS_LINK: Final = "code.previous"
"""The update records the commit it replaced here: the one a rollback goes back to."""
LOCK_FD_VARIABLE: Final = "DEPLOY_LOCK_FD"
"""The update's open descriptor of deploy.lock, which the retention it calls holds through."""
DRY_RUN_FILE: Final = "retention-dry-run.txt"
"""The last dry run's digest and list, so a refused `--approved` can say what changed."""
VERIFY_CHUNK: Final = 1 << 20


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--yes", action="store_true", help="remove the list (with --approved, or unattended)"
    )
    parser.add_argument(
        "--approved", metavar="DIGEST", help="remove only if the list is still the dry run's"
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="read each backup the rule keeps whole (gzip test); minutes for many backups",
    )


def command(
    installation: Installation,
    own_tree: Path,
    arguments: argparse.Namespace,
    say: Callable[[str], None],
) -> int:
    """`retain` with add_arguments' options."""
    approved = str(arguments.approved) if arguments.approved else None
    remove, verify = bool(arguments.yes), bool(arguments.verify)
    return retain(installation, own_tree, remove=remove, approved=approved, verify=verify, say=say)


@dataclass(frozen=True)
class Survey:
    kind: Kind
    folder: Path
    policy: Policy
    verdicts: dict[Path, Reason | None]
    """Every entry with the kind's name, with its reason to stay or None."""
    left_alone: int
    """Entries whose names or sorts are not the deploy's, never looked at again."""
    not_a_time: list[str] = field(default_factory=list)
    note: str | None = None


def retain(
    installation: Installation,
    own_tree: Path,
    *,
    remove: bool,
    approved: str | None,
    verify: bool,
    say: Callable[[str], None],
) -> int:
    """0 for a dry run or a full removal, 1 when an entry was not removed or the run stopped,
    2 when refused before anything was removed."""
    try:
        check_installation(installation)
        settings = read_settings(installation)
        if not settings.kinds:
            say("No kind in retention.toml (or no retention.toml): everything stays.")
            return 0
        if remove and approved is None and not settings.unattended:
            message = "--yes needs --approved <digest> from a dry run (or unattended = true)"
            raise RetentionRefused(message)
        with installation_lock(installation):
            surveys = [
                survey(kind, kind_settings, own_tree.resolve(), verify=verify)
                for kind, kind_settings in settings.kinds.items()
            ]
            say(f"Retention for the installation {installation.directory}.")
            if missing := [kind for kind in Kind if kind not in settings.kinds]:
                say(f"Not in retention.toml, so every one stays: {', '.join(missing)}.")
            for each in surveys:
                _say_survey(each, say)
            going = [
                (path, each) for each in surveys for path, why in each.verdicts.items() if not why
            ]
            sizes = {path: size_of(path) for path, _ in going}
            for path, _ in going:
                say(f"  goes  {path}  {_bytes(sizes[path])}")
            total = sum(sizes.values())
            digest = list_digest([path for path, _ in going])
            say(f"In all {len(going)} go: {_bytes(total)} ({total:,} bytes). List {digest}.")
            if not remove:
                _keep_dry_run(installation, digest, [path for path, _ in going])
                say(f"Dry run: nothing removed. This list only: retain --yes --approved {digest}")
                return 0
            if not going:
                say("Nothing goes.")
                return 0
            _check_approval(installation, settings.unattended, approved, digest, going, say)
            return remove_listed(going, own_tree.resolve(), say)
    except (RetentionRefused, OSError) as error:
        say(f"Retention refused, nothing removed: {error}")
        return 2


def check_installation(installation: Installation) -> None:
    """Refuse a folder that is not the installation its deploy.env names."""
    if not installation.environment_file.is_file():
        message = f"{installation.directory} has no deploy.env: not an installation"
        raise RetentionRefused(message)
    recorded = installation.variables().get("DEPLOY_DIRECTORY", "")
    if not recorded or Path(recorded).resolve() != installation.directory.resolve():
        message = f"deploy.env's DEPLOY_DIRECTORY is {recorded!r}, not {installation.directory}"
        raise RetentionRefused(message)


@contextlib.contextmanager
def installation_lock(installation: Installation) -> Iterator[None]:
    """Hold deploy.lock for the run, or go on under the update's hold when it handed its
    descriptor down; refuse when another holds it."""
    lock = installation.lock_file
    inherited = os.environ.get(LOCK_FD_VARIABLE)
    if inherited is None:
        with lock.open("a+b") as handle:
            if not locked(handle, lock=True):
                message = f"an update or another retention holds {lock}"
                raise RetentionRefused(message)
            try:
                yield
            finally:
                locked(handle, lock=False)
        return
    if not inherited.isdigit():
        message = f"{LOCK_FD_VARIABLE} is {inherited!r}, not a descriptor"
        raise RetentionRefused(message)
    descriptor, held = os.fstat(int(inherited)), os.stat(lock)
    if (descriptor.st_dev, descriptor.st_ino) != (held.st_dev, held.st_ino):
        message = f"{LOCK_FD_VARIABLE} is not {lock}"
        raise RetentionRefused(message)
    with os.fdopen(int(inherited), "a+b", closefd=False) as handle:
        if not locked(handle, lock=True):  # the same open file: succeeds while the update holds it
            message = f"{LOCK_FD_VARIABLE} does not hold {lock}"
            raise RetentionRefused(message)
        yield  # the update releases it when it ends


def survey(kind: Kind, settings: KindSettings, own_tree: Path, *, verify: bool) -> Survey:
    folder = settings.folder
    if folder.is_symlink() or not folder.is_dir():
        message = f"the {kind} folder {folder} is not a folder"
        raise RetentionRefused(message)
    folder = folder.resolve()
    entries: list[Entry] = []
    left_alone = 0
    not_a_time: list[str] = []
    for path in sorted(folder.iterdir()):
        sort_fits = path.is_file() if kind is Kind.ARCHIVES else path.is_dir()
        if not NAME_PATTERNS[kind].fullmatch(path.name) or path.is_symlink() or not sort_fits:
            left_alone += 1
        elif (entry := _entry(kind, path)) is None:
            left_alone += 1
            not_a_time.append(path.name)
        else:
            entries.append(entry)
    if missing := sorted(settings.policy.keep_named - {entry.name for entry in entries}):
        message = f"keep_named names {missing}, which are not {kind} entries in {folder}"
        raise RetentionRefused(message)
    protected, has_previous = protected_code(folder, own_tree) if kind is Kind.CODE else ({}, True)
    restorable = (
        _restorable_in(folder, settings.minimum_archive_bytes, verify=verify)
        if kind is Kind.BACKUPS and (verify or settings.minimum_archive_bytes)
        else always_restorable
    )
    verdicts = decide(entries, settings.policy, protected, restorable)
    note = None
    if not has_previous and settings.policy.keep_newest is not None:
        verdicts = {name: why or Reason.NO_PREVIOUS for name, why in verdicts.items()}
        note = f"no {PREVIOUS_LINK} link to a code folder beside it: no code folder goes"
    paths = {folder / name: why for name, why in verdicts.items()}
    return Survey(kind, folder, settings.policy, paths, left_alone, not_a_time, note)


def _entry(kind: Kind, path: Path) -> Entry | None:
    """The entry, or None for a backup whose name is not a real time."""
    if kind is not Kind.BACKUPS:
        return Entry(path.name, datetime.fromtimestamp(path.lstat().st_mtime, UTC))
    try:
        made = datetime.strptime(path.name, BACKUP_NAME_FORMAT).replace(tzinfo=UTC)
    except ValueError:
        return None
    files = [path / name for name in BACKUP_FILES]
    complete = all(file.is_file() and file.stat().st_size > 0 for file in files)
    return Entry(path.name, made, complete)


def _restorable_in(folder: Path, minimum_bytes: int, *, verify: bool) -> Callable[[str], bool]:
    """Whether each of a backup's archives has at least `minimum_bytes` and, with `verify`,
    reads whole as gzip, as `gzip -t` checks it."""

    def restorable(name: str) -> bool:
        try:
            for archive in BACKUP_FILES:
                if (folder / name / archive).stat().st_size < minimum_bytes:
                    return False
                with gzip.open(folder / name / archive, "rb") as stream:
                    while verify and stream.read(VERIFY_CHUNK):
                        pass
        except (OSError, EOFError, zlib.error):
            return False
        return True

    return restorable


def protected_code(folder: Path, own_tree: Path) -> tuple[dict[str, Reason], bool]:
    """The code folders that stay whatever the settings: the running one (refused when `code`
    names none here), the rollback's and this command's own; and whether a rollback is
    recorded."""
    running = _code_target(folder, folder / RUNNING_LINK)
    if running is None:
        message = f"{folder / RUNNING_LINK} is not a link to a code-<commit> folder beside it"
        raise RetentionRefused(message)
    protected = {running: Reason.RUNNING}
    previous = _code_target(folder, folder / PREVIOUS_LINK)
    if previous is not None:
        protected.setdefault(previous, Reason.PREVIOUS)
    if own_tree.parent == folder:
        protected.setdefault(own_tree.name, Reason.OWN_TREE)
    return protected, previous is not None


def _code_target(folder: Path, link: Path) -> str | None:
    if not link.is_symlink():
        return None
    try:
        target = link.resolve(strict=True)
    except OSError:
        return None
    fits = target.parent == folder and target.is_dir()
    return target.name if fits and NAME_PATTERNS[Kind.CODE].fullmatch(target.name) else None


def size_of(path: Path) -> int:
    """Bytes under `path`, links counted as themselves and never followed."""
    if not path.is_dir() or path.is_symlink():
        return path.lstat().st_size
    total = 0
    for root, folders, files in os.walk(path, followlinks=False):
        for name in [*folders, *files]:
            total += (Path(root) / name).lstat().st_size
    return total


def list_digest(paths: list[Path]) -> str:
    """The list's fingerprint: what a person approves after reading the dry run."""
    return hashlib.sha256("\n".join(map(str, paths)).encode()).hexdigest()[:16]


def _keep_dry_run(installation: Installation, digest: str, paths: list[Path]) -> None:
    text = "\n".join([digest, *map(str, paths)]) + "\n"
    write_atomically(installation.directory / DRY_RUN_FILE, text)


def _check_approval(
    installation: Installation,
    unattended: bool,  # noqa: FBT001 - the setting's value
    approved: str | None,
    digest: str,
    going: list[tuple[Path, Survey]],
    say: Callable[[str], None],
) -> None:
    if approved is None:
        if unattended:
            return
        message = "--yes needs --approved <digest> from a dry run (or unattended = true)"
        raise RetentionRefused(message)
    if approved == digest:
        return
    saved = installation.directory / DRY_RUN_FILE
    lines = saved.read_text(encoding="utf-8").splitlines() if saved.is_file() else []
    if lines[:1] == [approved]:
        before, now = set(lines[1:]), {str(path) for path, _ in going}
        for line in sorted(now - before):
            say(f"  now goes, not approved: {line}")
        for line in sorted(before - now):
            say(f"  approved, no longer goes: {line}")
    else:
        say(f"No saved dry run has the list {approved}.")
    message = f"the list is now {digest}, not the approved {approved}"
    raise RetentionRefused(message)


def remove_listed(
    going: list[tuple[Path, Survey]], own_tree: Path, say: Callable[[str], None]
) -> int:
    """Remove each listed entry; stop before a code folder `code` or `code.previous` now names."""
    failed = 0
    for index, (path, each) in enumerate(going):
        if each.kind is Kind.CODE:
            try:
                now = protected_code(each.folder, own_tree)[0].get(path.name)
            except RetentionRefused as error:
                now, problem = None, str(error)
            else:
                problem = f"it is {now} now" if now else ""
            if problem:
                say(f"STOPPED before {path}: {problem}; {len(going) - index} not removed.")
                return 1
        try:
            remove_exactly(path, each)
            say(f"  removed  {path}")
        except (RetentionRefused, OSError) as error:
            failed += 1
            say(f"  NOT removed  {path}: {error}")
    say(f"Removed {len(going) - failed} of {len(going)}; {failed} not removed.")
    return 1 if failed else 0


def remove_exactly(path: Path, survey: Survey) -> None:
    """Remove one entry `survey` listed to go, after checking it again: inside the kind's folder,
    the kind's name, not a link, and the kind's sort of entry."""
    if path.parent != survey.folder or path not in survey.verdicts or survey.verdicts[path]:
        message = f"{path} is not on the list of what goes"
        raise RetentionRefused(message)
    if not NAME_PATTERNS[survey.kind].fullmatch(path.name) or path.is_symlink():
        message = f"{path} is not a {survey.kind} entry the deploy made"
        raise RetentionRefused(message)
    if survey.kind is Kind.ARCHIVES:
        if not path.is_file():
            message = f"{path} is not a file"
            raise RetentionRefused(message)
        path.unlink()
    else:
        if not path.is_dir():
            message = f"{path} is not a folder"
            raise RetentionRefused(message)
        shutil.rmtree(path)


def _say_survey(each: Survey, say: Callable[[str], None]) -> None:
    staying = {path: why for path, why in each.verdicts.items() if why}
    counts: dict[Reason, int] = {}
    for why in staying.values():
        counts[why] = counts.get(why, 0) + 1
    reasons = ", ".join(f"{count} {why}" for why, count in counts.items()) or "none"
    policy = each.policy
    rule = (
        "keep everything"
        if policy.keep_newest is None
        else f"keep the newest {policy.keep_newest}"
        + (" and the first of each month" if policy.keep_first_of_month else "")
        + (f" and {len(policy.keep_named)} named" if policy.keep_named else "")
    )
    gone = len(each.verdicts) - len(staying)
    say(
        f"{each.kind} in {each.folder} ({rule}): {len(each.verdicts)} found, "
        f"{len(staying)} stay ({reasons}), {gone} go; {each.left_alone} other entries left alone."
    )
    if each.note:
        say(f"  {each.note}")
    for name in each.not_a_time:
        say(f"  left alone, not a real time: {each.folder / name}")
    for path, why in sorted(staying.items()):
        say(f"  stays {path}  {why}{_archive_sizes(path) if each.kind is Kind.BACKUPS else ''}")


def _archive_sizes(backup: Path) -> str:
    """A backup's archives with their sizes, so a reader sees a hollow one."""
    sizes = []
    for name in BACKUP_FILES:
        archive = backup / name
        sizes.append(f"{name} {_bytes(archive.stat().st_size) if archive.is_file() else 'missing'}")
    return f"  ({', '.join(sizes)})"


def _bytes(count: int) -> str:
    if count >= 1e8:
        return f"{count / 1e9:.2f} GB"
    return f"{count / 1e6:.1f} MB" if count >= 1e5 else f"{count:,} bytes"
