"""Materialize a seed's recorded Git revision without changing its input clone."""

from __future__ import annotations

import contextlib
import json
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from dmw_rg.source import SourceError

if TYPE_CHECKING:
    from collections.abc import Iterator


@contextlib.contextmanager
def recorded_checkout(clone: Path, descriptor: Path | None) -> Iterator[Path]:
    """The explicit working tree, or a disposable checkout of the recorded full commit.

    The clone is only an object source: its branch, index and dirty files are ignored.
    A missing recorded object fails locally; no fetch or checkout touches the clone.
    """
    if descriptor is None:
        yield clone
        return
    try:
        value = json.loads(descriptor.read_bytes())
    except (OSError, ValueError) as error:
        message = f"Cannot read RG seed source descriptor {descriptor}: {error}"
        raise SourceError(message) from error
    commit = value.get("commit") if isinstance(value, dict) else None
    if not isinstance(commit, str) or re.fullmatch(r"[0-9a-f]{40}", commit) is None:
        message = f"RG seed source descriptor {descriptor} must record a full Git commit."
        raise SourceError(message)
    with TemporaryDirectory(prefix="dmw-rg-source-") as temporary:
        checkout = Path(temporary) / "RG_data"
        try:
            for command in (
                [
                    "git",
                    "clone",
                    "--shared",
                    "--no-checkout",
                    "--",
                    str(clone.resolve()),
                    str(checkout),
                ],
                [
                    "git",
                    "-C",
                    str(checkout),
                    "-c",
                    "core.autocrlf=false",
                    "checkout",
                    "--detach",
                    commit,
                    "--",
                ],
            ):
                subprocess.run(command, check=True, capture_output=True, timeout=120)  # noqa: S603 - fixed Git arguments, no shell
        except (OSError, subprocess.SubprocessError) as error:
            message = f"Cannot check out recorded RG_data commit {commit} from {clone}."
            raise SourceError(message) from error
        yield checkout
