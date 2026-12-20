"""Bound line length where the formatter can't: a ratchet on long lines in the web app.

Prettier wraps the web app's code at its print width (`frontend/.prettierrc.json`, the one place
that says it; `just check-web-format`). It can't wrap a long string, a comment or a template
literal, so a file could still meet the 500-line cap by packing lines (WEB-8). This check counts,
for each file Prettier formats (`AREAS`: what `npm run format` names), the lines longer than that
width. A file may not gain one. Files with long lines are listed in
`scripts/line_length_baseline.toml` with their count and a reason; the list only shrinks
(`--tighten`). Python's line length is ruff's (E501, server/pyproject.toml).

What Prettier leaves is fixed here too, so nothing escapes it unseen. `frontend/.prettierignore`
may name only `LEFT_AS_THEY_ARE` (generated and vendored code) and, in its `packed` section, single
existing files that pass 500 lines once wrapped and wait to be split by job; that section only
shrinks, by its ceiling in scripts/owner_map.toml [baselines], and this check still bounds those
files' lines. A `prettier-ignore` comment is refused: the formatter's layout is the code's.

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
AREAS: Final = (Area("frontend", (".ts", ".tsx", ".mts", ".js", ".mjs", ".cjs", ".css")),)
# The folders Prettier leaves, from frontend/: generated code, which scripts/check_generated.py
# compares byte for byte, and code another repository owns (src/vendor/README.md).
LEFT_AS_THEY_ARE: Final = ("src/api/generated", "src/vendor")
FORMATTER_ESCAPE: Final = "prettier-ignore"
TIGHTEN_COMMAND: Final = "python scripts/check_line_length.py --tighten"
FIX_ADVICE: Final = (
    "`npm --prefix frontend run format` wraps code; break a long comment over lines, and split "
    "a long string or give it a name of its own."
)
SHOWN_LINE_NUMBERS: Final = 8


def bound(repository: Path) -> int:
    """The formatter's print width: the longest line the check allows."""
    configuration = json.loads((repository / FORMATTER_CONFIGURATION).read_text(encoding="utf-8"))
    width = configuration.get("printWidth")
    if type(width) is not int or width < 1:
        message = f"{FORMATTER_CONFIGURATION}: printWidth must be a positive integer."
        raise ValueError(message)
    return width


def formatted_files(repository: Path) -> list[PurePosixPath]:
    """The files Prettier formats, packed ones included: `AREAS` without `LEFT_AS_THEY_ARE`."""
    base = PurePosixPath(FORMATTER_IGNORE.parent.as_posix())
    left = tuple(base / folder for folder in LEFT_AS_THEY_ARE)
    return [
        relative
        for relative in source_files(repository, AREAS)
        if not any(relative.is_relative_to(folder) for folder in left)
    ]


def long_lines(repository: Path, width: int) -> dict[str, list[int]]:
    """For each formatted file with a line over `width` characters, those lines' numbers."""
    found: dict[str, list[int]] = {}
    for relative in formatted_files(repository):
        text = (repository / relative).read_text(encoding="utf-8", errors="replace")
        numbers = [n for n, line in enumerate(text.splitlines(), 1) if len(line) > width]
        if numbers:
            found[str(relative)] = numbers
    return found


def escape_problems(repository: Path) -> list[str]:
    """Each `prettier-ignore` comment in a formatted file."""
    return [
        f"{relative}:{number}: {FORMATTER_ESCAPE} keeps a hand layout from the formatter. Remove "
        "it; a layout that needs explaining needs a name (a constant or a function) instead."
        for relative in formatted_files(repository)
        for number, line in enumerate(
            (repository / relative).read_text(encoding="utf-8", errors="replace").splitlines(), 1
        )
        if FORMATTER_ESCAPE in line
    ]


def ignore_problems(repository: Path) -> list[str]:
    """Each `.prettierignore` entry that is neither one of `LEFT_AS_THEY_ARE` nor one existing
    file in the packed section (relative to `frontend/`, as Prettier reads it)."""
    ignore = repository / FORMATTER_IGNORE
    if not ignore.is_file():
        return []
    packed = ignore_section(ignore, PACKED_SECTION)
    entries = [
        line.strip()
        for line in ignore.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    name = FORMATTER_IGNORE.as_posix()
    problems = [
        f"{name}: {entry!r} is neither a folder the formatter leaves "
        f"({', '.join(LEFT_AS_THEY_ARE)}) nor in its {PACKED_SECTION} section."
        for entry in entries
        if entry not in packed and entry not in LEFT_AS_THEY_ARE
    ]
    problems += [
        f"{name}: {entry!r} in its {PACKED_SECTION} section is not one existing file. List single "
        "files only, and delete a file's line once it is split or gone."
        for entry in packed
        if any(mark in entry for mark in "*?[]!\\")
        or not (repository / FORMATTER_IGNORE.parent / entry).is_file()
    ]
    return problems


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
    messages += ignore_problems(arguments.root) + escape_problems(arguments.root)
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
