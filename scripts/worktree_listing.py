"""The package worktrees in .local/wt and what retiring each needs (`just wt list`;
scripts/worktrees.py): its registration, its owner file's last date, merged or not. It reads;
it changes nothing."""

from __future__ import annotations

import datetime
import re
import tomllib
from typing import TYPE_CHECKING, Final

from worktree_guards import Registration, merged, worktree_root, worktrees

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

ISO_DATE: Final = re.compile(r"\d{4}-\d{2}-\d{2}")


def today() -> datetime.date:
    return datetime.datetime.now(tz=datetime.UTC).date()


def expiry(owner_file: Path) -> datetime.date | str | None:
    """The last date in the owner file's `expires`, which may also name a condition; why it
    can't be read, as text."""
    try:
        expires = str(tomllib.loads(owner_file.read_text(encoding="utf-8")).get("expires", ""))
        dates = ISO_DATE.findall(expires)
        return datetime.date.fromisoformat(dates[-1]) if dates else None
    except (OSError, ValueError) as error:  # TOMLDecodeError is a ValueError
        return f"unreadable owner file ({error})"


def packages(repository: Path) -> Iterator[tuple[Path, Registration, datetime.date | str | None]]:
    """Each package worktree in .local/wt: its tree, its registration and its owner file's last
    date (or why there is none to read)."""
    root = worktree_root(repository)
    for tree, registration in sorted(worktrees(repository).items()):
        if tree.parent == root and registration.branch.startswith("refs/heads/wt/"):
            owner_file = root / f"{tree.name}.owner.toml"
            yield (
                tree,
                registration,
                expiry(owner_file) if owner_file.is_file() else "no owner file",
            )


def listing(repository: Path, *, stale_only: bool) -> None:
    for tree, registration, expires in packages(repository):
        branch = registration.branch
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
