"""Short-lived bare repositories that borrow other repositories' objects: the quarantine of a
private mirror fetch (ADR-0035 D5) and a project checkpoint's staging (ADR-0042).

A scratch repository reads the objects it borrows through Git alternates and writes only its
own, so nothing new enters a borrowed repository's object store and nothing is copied.
"""

from __future__ import annotations

import logging
import shutil
import stat
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

_logger: Final = logging.getLogger(__name__)


def borrow_objects(directory: Path, repositories: Sequence[Path]) -> None:
    """Let the bare repository at `directory` read the objects of each repository in
    `repositories` (their `.git` folders), through `objects/info/alternates`. Its lines end
    in `\\n` alone on every platform: Git reads a carriage return as part of the path."""
    lines = "".join(
        f"{(repository / 'objects').resolve().as_posix()}\n" for repository in repositories
    )
    (directory / "objects" / "info" / "alternates").write_text(
        lines, encoding="utf-8", newline="\n"
    )


def remove_scratch(directory: Path) -> bool:
    """Delete a scratch repository; never raises, so it cannot hide the error that ended its
    work. Git writes object and pack files read-only, which Windows will not delete, so they
    are made writable first. `False` if something is left for a later attempt."""

    def writable_and_again(function: Callable[[str], object], path: str, _: BaseException) -> None:
        Path(path).chmod(stat.S_IWRITE | stat.S_IREAD)
        function(path)

    try:
        if directory.exists():
            shutil.rmtree(directory, onexc=writable_and_again)
    except OSError:
        _logger.warning("A scratch repository could not be deleted yet; a later attempt will")
        return False
    return True
