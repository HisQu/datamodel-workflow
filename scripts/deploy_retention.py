"""Retention of what a deploy leaves on a server (docs/deploy.md D-9): the kinds, their settings
in the installation's retention.toml, and `decide`, the one rule that says what stays and why.

Each deploy leaves a backup in the installation's backups/, a code folder `code-<commit>` beside
the `code` link that names the running one, and the commit's archive `dmw-<commit>.tar.gz` in
the folder the update runs from. Without retention.toml, or without a kind's `keep_newest`,
every one of that kind stays. deploy_retention_run.py finds the entries, prints the list and
removes it. Standard library only, so it runs with the server's own python3.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Final

from deploy_installation import BACKUP_NAME_PATTERN

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from datetime import datetime

    from deploy_installation import Installation

SETTINGS_FILE: Final = "retention.toml"


class Kind(StrEnum):
    BACKUPS = "backups"
    CODE = "code"
    ARCHIVES = "archives"


NAME_PATTERNS: Final = {
    Kind.BACKUPS: BACKUP_NAME_PATTERN,
    Kind.CODE: re.compile(r"code-[0-9a-f]{7,40}"),
    Kind.ARCHIVES: re.compile(r"dmw-[0-9a-f]{7,40}\.tar\.gz"),  # deploy_archive.py's name
}
"""The names the deploy gives what it makes; nothing else in a kind's folder is ever touched."""


class Reason(StrEnum):
    """Why an entry stays."""

    RUNNING = "running"
    PREVIOUS = "previous (the rollback)"
    OWN_TREE = "this command's own code"
    NAMED = "named"
    INCOMPLETE = "incomplete"
    NOT_RESTORABLE = "kept, not restorable"
    UNLIMITED = "no keep_newest set"
    NO_PREVIOUS = "no code.previous recorded"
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


def always_restorable(_name: str) -> bool:
    return True


def decide(
    entries: Sequence[Entry],
    policy: Policy,
    protected: Mapping[str, Reason],
    restorable: Callable[[str], bool] = always_restorable,
) -> dict[str, Reason | None]:
    """Each entry's reason to stay, or None for one that goes. Protected, named and incomplete
    entries always stay and do not count. Of the rest, the newest `keep_newest` that are
    `restorable` stay, and with keep_first_of_month the oldest restorable complete entry of each
    calendar month (UTC). An entry the rule would keep but that is not restorable stays as such,
    does not count, and the next one is kept in its place. `restorable` is asked only for
    entries the rule would keep, each at most once."""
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
    checked: dict[str, bool] = {}

    def verified(name: str) -> bool:
        if name not in checked:
            checked[name] = restorable(name)
        return checked[name]

    oldest_first = sorted(entries, key=lambda entry: (entry.made, entry.name))
    newest: set[str] = set()
    for entry in reversed(oldest_first):
        if len(newest) == policy.keep_newest:
            break
        if entry.name not in fixed and verified(entry.name):
            newest.add(entry.name)
    monthly: dict[tuple[int, int], str] = {}
    for entry in oldest_first if policy.keep_first_of_month else ():
        month = (entry.made.year, entry.made.month)
        if entry.complete and month not in monthly:
            if entry.name in fixed or entry.name in newest or verified(entry.name):
                monthly[month] = entry.name
    verdicts: dict[str, Reason | None] = {}
    for entry in entries:
        if entry.name in fixed:
            verdicts[entry.name] = fixed[entry.name]
        elif entry.name in newest:
            verdicts[entry.name] = Reason.NEWEST
        elif entry.name in monthly.values():
            verdicts[entry.name] = Reason.FIRST_OF_MONTH
        elif checked.get(entry.name) is False:
            verdicts[entry.name] = Reason.NOT_RESTORABLE
        else:
            verdicts[entry.name] = None
    return verdicts


# ---------------------------------------------------------------- settings


class RetentionRefused(Exception):  # noqa: N818 - a refusal, the module's one outcome word
    """The settings or the folders are not what retention may act on; nothing was removed."""


@dataclass(frozen=True)
class KindSettings:
    folder: Path
    policy: Policy
    minimum_archive_bytes: int = 0
    """Backups only: a kept backup with an archive smaller than this is not restorable."""


@dataclass(frozen=True)
class RetentionSettings:
    kinds: dict[Kind, KindSettings]
    unattended: bool = False
    """Whether `retain --yes` may remove without an approved list's digest (after a deploy)."""


def read_settings(installation: Installation) -> RetentionSettings:
    """The kinds retention.toml limits, each with its one folder. A kind it does not name,
    or names without keep_newest, keeps everything."""
    path = installation.directory / SETTINGS_FILE
    if not path.is_file():
        return RetentionSettings({})
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        message = f"{path} is not TOML: {error}"
        raise RetentionRefused(message) from error
    known = {*Kind, "unattended"}
    if unknown := sorted(set(document) - known):
        message = f"{path}: unknown keys {unknown}; known: {sorted(known)}"
        raise RetentionRefused(message)
    unattended = document.get("unattended", False)
    if not isinstance(unattended, bool):
        message = f"{path}: unattended must be true or false"
        raise RetentionRefused(message)
    kinds = {
        kind: _kind_settings(installation, kind, document[kind], f"{path} [{kind}]")
        for kind in Kind
        if kind in document
    }
    return RetentionSettings(kinds, unattended)


def _kind_settings(
    installation: Installation, kind: Kind, table: object, where: str
) -> KindSettings:
    if not isinstance(table, dict):
        message = f"{where} is not a table"
        raise RetentionRefused(message)
    known = {"keep_newest", "keep_first_of_month", "keep_named"}
    known.add("minimum_archive_bytes" if kind is Kind.BACKUPS else "folder")
    if unknown := sorted(set(table) - known):
        message = f"{where}: unknown keys {unknown}; known: {sorted(known)}"
        raise RetentionRefused(message)
    keep_newest = table.get("keep_newest")
    first_of_month = table.get("keep_first_of_month", False)
    named = table.get("keep_named", [])
    minimum = table.get("minimum_archive_bytes", 0)
    problem = (
        "minimum_archive_bytes must be a whole number of at least 0"
        if type(minimum) is not int or minimum < 0
        else "keep_newest must be a whole number of at least 1"
        if keep_newest is not None and (type(keep_newest) is not int or keep_newest < 1)
        else "keep_first_of_month must be true or false"
        if not isinstance(first_of_month, bool)
        else "keep_named must be a list of names"
        if not isinstance(named, list) or not all(isinstance(name, str) for name in named)
        else None
    )
    if problem:
        message = f"{where} {problem}"
        raise RetentionRefused(message)
    if kind is Kind.BACKUPS:
        folder = installation.backups_directory
    else:
        named_folder = table.get("folder")
        if not isinstance(named_folder, str) or not Path(named_folder).is_absolute():
            message = f"{where} needs `folder`, an absolute path"
            raise RetentionRefused(message)
        folder = Path(named_folder)
    return KindSettings(folder, Policy(keep_newest, first_of_month, frozenset(named)), minimum)
