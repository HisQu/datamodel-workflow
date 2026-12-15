"""Retention of what a deploy leaves on a server (docs/deploy.md D-9): `deploy_setup.py retain`.

Each deploy leaves a backup in the installation's backups/, a code folder `code-<commit>` beside
the `code` link that names the running one, and the commit's archive `dmw-<commit>.tar.gz` in
the folder the update runs from. Nothing removes them by itself. The installation's
retention.toml says how many of each stay; without it, or without a kind's `keep_newest`, every
one of that kind stays. `decide` is the one rule that says what stays and why; the rest finds the
entries, prints the list and, only when asked, removes exactly the entries on it: one path at a
time, each re-checked against its kind's name pattern inside its kind's one folder, never a link.
Standard library only, so it runs with the server's own python3.
"""

from __future__ import annotations

import os
import re
import shutil
import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from deploy_installation import Installation

SETTINGS_FILE: Final = "retention.toml"
BACKUP_FILES: Final = ("mongo.archive.gz", "server-data.tar.gz")
"""What `deploy_setup.py restore` reads; a backup without both cannot be restored."""
RUNNING_LINK: Final = "code"
PREVIOUS_LINK: Final = "code.previous"
"""The update records the commit it replaced here: the one a rollback goes back to."""


class Kind(StrEnum):
    BACKUPS = "backups"
    CODE = "code"
    ARCHIVES = "archives"


NAME_PATTERNS: Final = {
    Kind.BACKUPS: re.compile(r"\d{8}T\d{6}Z"),
    Kind.CODE: re.compile(r"code-[0-9a-f]{7,40}"),
    Kind.ARCHIVES: re.compile(r"dmw-[0-9a-f]{7,40}\.tar\.gz"),
}
"""The names the deploy gives what it makes; nothing else in a kind's folder is ever touched."""


class Reason(StrEnum):
    """Why an entry stays."""

    RUNNING = "running"
    PREVIOUS = "previous (the rollback)"
    OWN_TREE = "this command's own code"
    NAMED = "named"
    INCOMPLETE = "incomplete"
    UNLIMITED = "no keep_newest set"
    NEWEST = "newest"
    FIRST_OF_MONTH = "first of its month"


@dataclass(frozen=True)
class Policy:
    keep_newest: int | None = None
    """None keeps every entry: today's behaviour, and the default."""
    keep_first_of_month: bool = False
    keep_named: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Entry:
    name: str
    made: datetime
    complete: bool = True


def decide(
    entries: Sequence[Entry], policy: Policy, protected: Mapping[str, Reason]
) -> dict[str, Reason | None]:
    """Each entry's reason to stay, or None for one that goes. Protected, named and incomplete
    entries always stay and do not count toward keep_newest; the oldest complete entry of each
    calendar month (UTC) stays when keep_first_of_month is set."""
    fixed: dict[str, Reason] = {}
    for entry in entries:
        if reason := protected.get(entry.name):
            fixed[entry.name] = reason
        elif entry.name in policy.keep_named:
            fixed[entry.name] = Reason.NAMED
        elif not entry.complete:
            fixed[entry.name] = Reason.INCOMPLETE
    if policy.keep_newest is None:
        return {entry.name: fixed.get(entry.name, Reason.UNLIMITED) for entry in entries}
    counted = sorted(
        (entry for entry in entries if entry.name not in fixed),
        key=lambda entry: (entry.made, entry.name),
    )
    newest = {entry.name for entry in counted[len(counted) - policy.keep_newest :]}
    first_of_month: dict[tuple[int, int], str] = {}
    if policy.keep_first_of_month:
        for entry in sorted(entries, key=lambda entry: (entry.made, entry.name)):
            if entry.complete:
                first_of_month.setdefault((entry.made.year, entry.made.month), entry.name)
    monthly = set(first_of_month.values())
    verdicts: dict[str, Reason | None] = {}
    for entry in entries:
        if entry.name in fixed:
            verdicts[entry.name] = fixed[entry.name]
        elif entry.name in newest:
            verdicts[entry.name] = Reason.NEWEST
        elif entry.name in monthly:
            verdicts[entry.name] = Reason.FIRST_OF_MONTH
        else:
            verdicts[entry.name] = None
    return verdicts


# ---------------------------------------------------------------- settings


class RetentionRefused(Exception):
    """The settings or the folders are not what retention may act on; nothing was removed."""


@dataclass(frozen=True)
class KindSettings:
    folder: Path
    policy: Policy


def read_settings(installation: Installation) -> dict[Kind, KindSettings]:
    """The kinds retention.toml limits, each with its one folder. A kind it does not name,
    or names without keep_newest, keeps everything."""
    path = installation.directory / SETTINGS_FILE
    if not path.is_file():
        return {}
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise RetentionRefused(f"{path} is not TOML: {error}") from error
    if unknown := sorted(set(document) - set(Kind)):
        raise RetentionRefused(f"{path}: unknown sections {unknown}; known: {sorted(Kind)}")
    settings: dict[Kind, KindSettings] = {}
    for kind in Kind:
        if kind in document:
            settings[kind] = _kind_settings(installation, kind, document[kind], path)
    return settings


def _kind_settings(
    installation: Installation, kind: Kind, table: object, path: Path
) -> KindSettings:
    where = f"{path} [{kind}]"
    if not isinstance(table, dict):
        raise RetentionRefused(f"{where} is not a table")
    known = {"keep_newest", "keep_first_of_month", "keep_named"} | (
        set() if kind is Kind.BACKUPS else {"folder"}
    )
    if unknown := sorted(set(table) - known):
        raise RetentionRefused(f"{where}: unknown keys {unknown}; known: {sorted(known)}")
    keep_newest = table.get("keep_newest")
    if keep_newest is not None and (type(keep_newest) is not int or keep_newest < 1):
        raise RetentionRefused(f"{where} keep_newest must be a whole number of at least 1")
    first_of_month = table.get("keep_first_of_month", False)
    named = table.get("keep_named", [])
    if not isinstance(first_of_month, bool):
        raise RetentionRefused(f"{where} keep_first_of_month must be true or false")
    if not isinstance(named, list) or not all(isinstance(name, str) for name in named):
        raise RetentionRefused(f"{where} keep_named must be a list of names")
    if kind is Kind.BACKUPS:
        folder = installation.directory / "backups"
    else:
        named_folder = table.get("folder")
        if not isinstance(named_folder, str) or not Path(named_folder).is_absolute():
            raise RetentionRefused(f"{where} needs `folder`, an absolute path")
        folder = Path(named_folder)
    policy = Policy(keep_newest, first_of_month, frozenset(named))
    return KindSettings(folder, policy)


# ---------------------------------------------------------------- the folders


@dataclass(frozen=True)
class Survey:
    kind: Kind
    folder: Path
    policy: Policy
    verdicts: dict[Path, Reason | None]
    """Every entry whose name is the kind's pattern, with its reason to stay or None."""
    left_alone: int
    """Entries in the folder whose names are not the deploy's: never looked at again."""


def check_installation(installation: Installation) -> None:
    """Refuse a folder that is not the installation its deploy.env names."""
    environment = installation.environment_file
    if not environment.is_file():
        raise RetentionRefused(f"{installation.directory} has no deploy.env: not an installation")
    recorded = installation.variables().get("DEPLOY_DIRECTORY", "")
    if not recorded or Path(recorded).resolve() != installation.directory.resolve():
        raise RetentionRefused(
            f"deploy.env's DEPLOY_DIRECTORY is {recorded!r}, not {installation.directory}"
        )


def survey(kind: Kind, settings: KindSettings, own_tree: Path) -> Survey:
    folder = settings.folder
    if folder.is_symlink() or not folder.is_dir():
        raise RetentionRefused(f"the {kind} folder {folder} is not a folder")
    folder = folder.resolve()
    pattern = NAME_PATTERNS[kind]
    entries: list[Entry] = []
    left_alone = 0
    for path in sorted(folder.iterdir()):
        if not pattern.fullmatch(path.name) or path.is_symlink():
            left_alone += 1
            continue
        if kind is Kind.ARCHIVES and not path.is_file():
            left_alone += 1
            continue
        if kind is not Kind.ARCHIVES and not path.is_dir():
            left_alone += 1
            continue
        entries.append(_entry(kind, path))
    protected = _protected(folder, own_tree) if kind is Kind.CODE else {}
    verdicts = decide(entries, settings.policy, protected)
    return Survey(
        kind, folder, settings.policy, {folder / n: v for n, v in verdicts.items()}, left_alone
    )


def _entry(kind: Kind, path: Path) -> Entry:
    if kind is Kind.BACKUPS:
        made = datetime.strptime(path.name, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
        complete = all((path / name).is_file() for name in BACKUP_FILES)
        return Entry(path.name, made, complete)
    return Entry(path.name, datetime.fromtimestamp(path.lstat().st_mtime, UTC))


def _protected(folder: Path, own_tree: Path) -> dict[str, Reason]:
    """The running code folder (refused if `code` names none here), the rollback's and this
    command's own."""
    running = folder / RUNNING_LINK
    target = running.resolve() if running.is_symlink() else None
    if (
        target is None
        or target.parent != folder
        or not NAME_PATTERNS[Kind.CODE].fullmatch(target.name)
    ):
        raise RetentionRefused(f"{running} is not a link to a code-<commit> folder beside it")
    protected = {target.name: Reason.RUNNING}
    previous = folder / PREVIOUS_LINK
    if previous.is_symlink() and (rollback := previous.resolve()).parent == folder:
        protected.setdefault(rollback.name, Reason.PREVIOUS)
    if own_tree.parent == folder:
        protected.setdefault(own_tree.name, Reason.OWN_TREE)
    return protected


# ---------------------------------------------------------------- the list and the removal


def size_of(path: Path) -> int:
    """Bytes under `path`, links counted as themselves and never followed."""
    if not path.is_dir() or path.is_symlink():
        return path.lstat().st_size
    total = 0
    for root, folders, files in os.walk(path, followlinks=False):
        for name in [*folders, *files]:
            total += (Path(root) / name).lstat().st_size
    return total


def remove_exactly(path: Path, survey: Survey) -> None:
    """Remove one entry `survey` listed to go, after checking it again: inside the kind's folder,
    the kind's name, not a link, and the kind's sort of entry."""
    if path.parent != survey.folder or path not in survey.verdicts or survey.verdicts[path]:
        raise RetentionRefused(f"{path} is not on the list of what goes")
    if not NAME_PATTERNS[survey.kind].fullmatch(path.name) or path.is_symlink():
        raise RetentionRefused(f"{path} is not a {survey.kind} entry the deploy made")
    if survey.kind is Kind.ARCHIVES:
        if not path.is_file():
            raise RetentionRefused(f"{path} is not a file")
        path.unlink()
    else:
        if not path.is_dir():
            raise RetentionRefused(f"{path} is not a folder")
        shutil.rmtree(path)


def retain(
    installation: Installation, own_tree: Path, *, remove: bool, say: Callable[[str], None]
) -> int:
    """Print what stays and why, then what goes; remove it only with `remove`. 0 when every
    listed entry went (or a dry run), 1 when one could not be removed, 2 when refused."""
    try:
        check_installation(installation)
        settings = read_settings(installation)
        surveys = [survey(kind, settings[kind], own_tree.resolve()) for kind in settings]
    except (RetentionRefused, OSError) as error:
        say(f"Retention refused, nothing removed: {error}")
        return 2
    say(f"Retention for the installation {installation.directory}.")
    if not surveys:
        say(f"No {SETTINGS_FILE} with a kind in it: everything stays.")
    missing = [kind for kind in Kind if kind not in settings]
    if surveys and missing:
        say(f"Not in {SETTINGS_FILE}, so every one stays: {', '.join(missing)}.")
    going = [
        (path, each) for each in surveys for path, reason in each.verdicts.items() if not reason
    ]
    for each in surveys:
        _say_survey(each, say)
    sizes = {path: size_of(path) for path, _ in going}
    for path, _ in going:
        say(f"  goes  {path}  {_bytes(sizes[path])}")
    total = sum(sizes.values())
    say(f"In all {len(going)} go: {_bytes(total)} ({total:,} bytes).")
    if not remove:
        say("Dry run: nothing was removed. `retain --yes` removes exactly this list.")
        return 0
    failed = 0
    for path, each in going:
        try:
            remove_exactly(path, each)
            say(f"  removed  {path}")
        except (RetentionRefused, OSError) as error:
            failed += 1
            say(f"  NOT removed  {path}: {error}")
    say(f"Removed {len(going) - failed} of {len(going)}; {failed} not removed.")
    return 1 if failed else 0


def _say_survey(each: Survey, say: Callable[[str], None]) -> None:
    staying = {path: reason for path, reason in each.verdicts.items() if reason}
    counts: dict[Reason, int] = {}
    for reason in staying.values():
        counts[reason] = counts.get(reason, 0) + 1
    why = ", ".join(f"{count} {reason}" for reason, count in counts.items()) or "none"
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
        f"{len(staying)} stay ({why}), {gone} go; {each.left_alone} other entries left alone."
    )
    for path, reason in sorted(staying.items()):
        say(f"  stays {path}  {reason}")


def _bytes(count: int) -> str:
    return f"{count / 1e9:.2f} GB" if count >= 1e8 else f"{count / 1e6:.1f} MB"
