"""Bound line length where the formatter can't: a ratchet on long lines in the web app.

Prettier wraps the web app's code at its print width (`frontend/.prettierrc.json`, the one place
that says it; `just check-web-format`). It can't wrap a long string, a comment or a template
literal, so a file could still meet the 500-line cap by packing lines (WEB-8). This check counts,
for each file in `AREAS`, the lines longer than that width. A file may not gain one. Files that
had long lines when the check was added are listed in `scripts/line_length_baseline.toml` with
their count and a reason; the list only shrinks (`--tighten`). Python's line length is ruff's
(E501, server/pyproject.toml); vendored code keeps its upstream's lines
(frontend/src/vendor/README.md).

Files that pass 500 lines once wrapped are left unformatted until they are split by job: the
`packed` section of `frontend/.prettierignore`. This check still bounds their lines, and refuses
an entry there that is not one existing file, so no glob or folder escapes the formatter; the
section only shrinks, by its ceiling in scripts/owner_map.toml [baselines].

Run from the repository root (`just check-line-length`); `--root` checks another folder, which
the guard's own test uses. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path, PurePosixPath
from typing import Final

from check_file_size import Area, source_files
from ratchet_baseline import Baseline, Change, compare, ignore_section

BASELINE_FILE: Final = Path(__file__).with_name("line_length_baseline.toml")
FORMATTER_CONFIGURATION: Final = Path("frontend/.prettierrc.json")
FORMATTER_IGNORE: Final = Path("frontend/.prettierignore")
PACKED_SECTION: Final = "packed"
AREAS: Final = (Area("frontend/src", (".ts", ".tsx", ".css")),)
# Code another repository owns, pinned byte for byte; changed upstream (its README).
VENDORED_CODE: Final = PurePosixPath("frontend/src/vendor")
TIGHTEN_COMMAND: Final = "python scripts/check_line_length.py --tighten"
FIX_ADVICE: Final = (
    "`npm --prefix frontend run format` wraps code; break a long comment over lines, and split "
    "a long string or give it a name of its own."
)
SHOWN_LINE_NUMBERS: Final = 8


def bound(repository: Path) -> int:
    """The formatter's print width: the longest line the check allows."""
    configuration = json.loads((repository / FORMATTER_CONFIGURATION).read_text(encoding="utf-8"))
    width = configuration["printWidth"]
    if type(width) is not int or width < 1:
        message = f"{FORMATTER_CONFIGURATION}: printWidth must be a positive integer."
        raise ValueError(message)
    return width


def long_lines(repository: Path, width: int) -> dict[str, list[int]]:
    """For each file in `AREAS` with a line over `width` characters, those lines' numbers."""
    found: dict[str, list[int]] = {}
    for relative in source_files(repository, AREAS):
        if relative.is_relative_to(VENDORED_CODE):
            continue
        text = (repository / relative).read_text(encoding="utf-8", errors="replace")
        numbers = [n for n, line in enumerate(text.splitlines(), 1) if len(line) > width]
        if numbers:
            found[str(relative)] = numbers
    return found


def packed_problems(repository: Path) -> list[str]:
    """Each entry of the packed section that is not one existing file (relative to `frontend/`,
    as Prettier reads it): a glob, a folder or a file that is gone."""
    ignore = repository / FORMATTER_IGNORE
    if not ignore.is_file():
        return []
    return [
        f"{FORMATTER_IGNORE.as_posix()}: {entry!r} in its {PACKED_SECTION} section is not one "
        "existing file. List single files only, and delete a file's line once it is split or gone."
        for entry in ignore_section(ignore, PACKED_SECTION)
        if any(mark in entry for mark in "*?[]!\\")
        or not (repository / FORMATTER_IGNORE.parent / entry).is_file()
    ]


def _where(numbers: list[int]) -> str:
    shown = ", ".join(str(number) for number in numbers[:SHOWN_LINE_NUMBERS])
    more = ", ..." if len(numbers) > SHOWN_LINE_NUMBERS else ""
    return f"line{'s' if len(numbers) > 1 else ''} {shown}{more}"


def problems(changes: list[Change], found: dict[str, list[int]], width: int) -> list[str]:
    messages = []
    for change in changes:
        path = change.key[0]
        numbers = found.get(path, [])
        if change.before is None:
            messages.append(
                f"{path}: {len(numbers)} line(s) over {width} characters ({_where(numbers)}). "
                f"{FIX_ADVICE} The baseline accepts no new file."
            )
        elif len(numbers) > change.before:
            messages.append(
                f"{path}: lines over {width} characters grew from {change.before} to "
                f"{len(numbers)} ({_where(numbers)}). {FIX_ADVICE}"
            )
        elif not numbers:
            messages.append(f"{path}: has no line over {width} now. Remove it: {TIGHTEN_COMMAND}")
        else:
            messages.append(
                f"{path}: lines over {width} characters fell from {change.before} to "
                f"{len(numbers)}. Lower the baseline: {TIGHTEN_COMMAND}"
            )
    return messages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    parser.add_argument("--baseline", type=Path, default=BASELINE_FILE, help="baseline file")
    parser.add_argument(
        "--tighten", action="store_true", help="lower the baseline to today's counts (never raises)"
    )
    arguments = parser.parse_args(argv)
    width = bound(arguments.root)
    found = long_lines(arguments.root, width)
    baseline = Baseline(arguments.baseline, "files", ("path",), "count")
    counts: dict[tuple[str, ...], int] = {(path,): len(n) for path, n in found.items()}
    messages = problems(compare(counts, baseline.entries, arguments.tighten), found, width)
    messages += packed_problems(arguments.root)
    if arguments.tighten:
        if baseline.write(counts):
            print(f"Baseline now lists {len(counts)} file(s).")
    else:
        total = sum(counts.values())
        print(f"Line length check: {total} line(s) over {width} characters, {len(found)} file(s).")
    for message in messages:
        print(message, file=sys.stderr)
    return 1 if messages else 0


if __name__ == "__main__":
    sys.exit(main())
