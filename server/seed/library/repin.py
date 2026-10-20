"""Keep the library seed's process definitions canonical and pinned to each other's current
versions.

Run from `server/`:

    uv run python seed/library/repin.py           # rewrite files in place
    uv run python seed/library/repin.py --check   # report only; exit 1 if anything is off

The rules are those of MVP 1's seed (`seed/processes/repin.py`, whose functions this
reuses): a pin is `<item id>@<blob id>`, the Git blob ID of the pinned item's file, and the
server stores every definition in one canonical byte form. It repeats until nothing
changes, because a new prompt version changes the step that pins it, which changes the
Workflow that pins the step. The history (`history/`) is recorded and never rewritten.
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from types import ModuleType

SEED_DIRECTORY: Final = Path(__file__).resolve().parent
ITEMS_DIRECTORY: Final = SEED_DIRECTORY / "items"
MAXIMUM_ROUNDS: Final = 10


def _mvp_1_repin() -> ModuleType:
    """MVP 1's repin module: its pin, canonical-form and blob functions."""
    specification = importlib.util.spec_from_file_location(
        "mvp_1_repin", SEED_DIRECTORY.parent / "processes" / "repin.py"
    )
    if specification is None or specification.loader is None:
        message = "seed/processes/repin.py is missing"
        raise FileNotFoundError(message)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


REPIN: Final = _mvp_1_repin()


def problems_after_one_round(*, write: bool) -> list[str]:
    """One pass; the files that are not canonical or not pinned to current versions. With
    `write`, those are rewritten."""
    files = REPIN.definition_files(ITEMS_DIRECTORY)
    versions = {
        REPIN.declared_item_id(path): REPIN.git_blob_id(path.read_bytes()) for path in files
    }
    problems: list[str] = []
    for path in files:
        content = path.read_bytes()
        try:
            result = REPIN.canonical(REPIN.repinned(content, versions))
        except DmwError as error:
            relative = path.relative_to(SEED_DIRECTORY).as_posix()
            message = f"{relative}: {error.message} {error.details}"
            raise REPIN.SeedFileInvalidError(message) from error
        if result != content:
            problems.append(path.relative_to(SEED_DIRECTORY).as_posix())
            if write:
                path.write_bytes(result)
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="Canonicalise and repin the library seed.")
    parser.add_argument("--check", action="store_true", help="report only")
    arguments = parser.parse_args()
    try:
        if arguments.check:
            problems = problems_after_one_round(write=False)
            for problem in problems:
                sys.stdout.write(f"not canonical or not pinned to current versions: {problem}\n")
            return 1 if problems else 0
        for _ in range(MAXIMUM_ROUNDS):
            changed = problems_after_one_round(write=True)
            for path in changed:
                sys.stdout.write(f"rewrote {path}\n")
            if not changed:
                return 0
    except REPIN.SeedFileInvalidError as error:
        sys.stderr.write(f"{error}\n")
        return 1
    sys.stderr.write(f"Pins did not settle after {MAXIMUM_ROUNDS} rounds.\n")
    return 1


if __name__ == "__main__":
    sys.exit(main())
