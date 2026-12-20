"""Keep source files small and modular: one size rule for every package's code, as a ratchet.

A hand-written file fails above 500 lines (AGENTS.md, "Code organisation"): Python anywhere, and
the TypeScript and CSS of the web app and the connector (`AREAS`, the one table of where the rule
applies). From 450 lines the check names the file and asks for a split by job while there is room
for one (SC-4, WEB-8, EDGES-9: files met the cap by packing lines and deleting explanation): the
files this branch changed, when Git can say which, and otherwise how many there are (`--near`
lists them all). That advice never fails the check. Files that were already over 500 when the
check was added are listed in `scripts/file_size_baseline.toml`, each with a reason. A new file
may not go over the limit, and a listed file may not grow. The list only shrinks: when a listed
file gets shorter, `--tighten` lowers its number (and drops it once it is within the limit).

Run from the repository root (`just check-file-size`); `--root` checks another folder, which
the guard's own test uses. Standard library only.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Final

from ratchet_baseline import Baseline, Baselined, Change, compare

if TYPE_CHECKING:
    from collections.abc import Iterator

BASELINE_FILE: Final = Path(__file__).with_name("file_size_baseline.toml")
SPLIT_FROM_LINES: Final = 450
FAIL_LINES: Final = 500
BASE_BRANCH: Final = "origin/v2"
SPLIT_ADVICE: Final = (
    "Split by job: move one job (the code that changes for one reason) into its own module "
    "beside it. Packing lines or deleting explanation to fit is not a split."
)


@dataclass(frozen=True, slots=True)
class Area:
    """A folder from the repository root, and the kinds of file the rule checks in it."""

    folder: str
    suffixes: tuple[str, ...]


AREAS: Final = (
    Area(".", (".py",)),
    Area("frontend/src", (".ts", ".tsx", ".css")),
    Area("connector/src", (".ts",)),
    Area("connector/test", (".ts",)),
)
# Folders that hold no hand-written source, by name wherever they are: environments, caches,
# build output, upstream files a seed carries pinned (`hosted-sources`) and local scratch
# (`.local` is git-ignored).
SKIPPED_DIRECTORIES: Final = frozenset(
    {
        ".git",
        ".local",
        ".venv",
        "node_modules",
        "__pycache__",
        "dist",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".import_linter_cache",
        "coverage",
        "hosted-sources",
    }
)
# Generated code, by path: the web app's types from the server's OpenAPI document, and the
# connector's from the server's schemas and GTA's.
GENERATED_DIRECTORIES: Final = frozenset(
    {
        "frontend/src/api/generated",
        "connector/src/config/generated",
        "connector/src/gta/generated",
        "connector/src/protocol/generated",
    }
)
TIGHTEN_COMMAND: Final = "python scripts/check_file_size.py --tighten"


def checked(relative: PurePosixPath, areas: tuple[Area, ...] = AREAS) -> bool:
    """Whether a rule applies to a file, by its table of areas (`AREAS` for this one)."""
    return any(
        relative.suffix in area.suffixes
        and (area.folder == "." or relative.is_relative_to(area.folder))
        for area in areas
    )


def source_files(repository: Path, areas: tuple[Area, ...] = AREAS) -> Iterator[PurePosixPath]:
    """Every hand-written file in `areas`, as its POSIX path from the root, in a stable order;
    the one walk the repository's source checks share (scripts/check_line_length.py too)."""
    for folder, directories, files in os.walk(repository):
        here = PurePosixPath(Path(folder).relative_to(repository).as_posix())
        directories[:] = sorted(
            name
            for name in directories
            if name not in SKIPPED_DIRECTORIES and str(here / name) not in GENERATED_DIRECTORIES
        )
        for name in sorted(files):
            relative = here / name
            if checked(relative, areas):
                yield relative


def measure(repository: Path) -> dict[str, int]:
    """Line count of every hand-written file the rule applies to, keyed by its POSIX path from
    the root."""
    counts: dict[str, int] = {}
    for relative in source_files(repository):
        text = (repository / relative).read_text(encoding="utf-8", errors="replace")
        counts[str(relative)] = len(text.splitlines())
    return dict(sorted(counts.items()))


def changed_on_branch(repository: Path) -> frozenset[str] | None:
    """The files this branch changed against BASE_BRANCH, committed or not, new files included;
    None when Git can't say (no repository, no BASE_BRANCH, as in some snapshots)."""
    commands = (
        ["git", "diff", "--name-only", "--relative", "--merge-base", BASE_BRANCH],
        ["git", "ls-files", "--others", "--exclude-standard"],
    )
    paths: set[str] = set()
    for command in commands:
        try:
            listed = subprocess.run(  # noqa: S603 - fixed git commands, no shell
                command, cwd=repository, capture_output=True, text=True, check=True, timeout=60
            )
        except (OSError, subprocess.SubprocessError):
            return None
        paths.update(line for line in listed.stdout.splitlines() if line)
    return frozenset(paths)


def problems(changes: list[Change], counts: dict[str, int]) -> list[str]:
    found = []
    for change in changes:
        path = change.key[0]
        before = change.before
        lines = counts.get(path, 0)
        if before is None:
            found.append(
                f"{path}: {lines} lines, over {FAIL_LINES}. {SPLIT_ADVICE} "
                "The baseline accepts no new file."
            )
        elif lines > before:
            found.append(
                f"{path}: grew from {before} to {lines} lines. "
                f"A file over the limit may not grow. {SPLIT_ADVICE}"
            )
        elif path not in counts:
            found.append(f"{path}: listed in the baseline but gone. Remove it: {TIGHTEN_COMMAND}")
        else:
            found.append(
                f"{path}: shrank from {before} to {lines} lines. "
                f"Lower the baseline: {TIGHTEN_COMMAND}"
            )
    return found


def near_the_cap(counts: dict[str, int]) -> dict[str, int]:
    """The files at SPLIT_FROM_LINES up to the cap: the ones to split by job before the cap
    forces a cut."""
    return {
        path: lines for path, lines in counts.items() if SPLIT_FROM_LINES <= lines <= FAIL_LINES
    }


def advice(near: dict[str, int], changed: frozenset[str] | None, *, every: bool) -> list[str]:
    """What the check tells a coder about the files near the cap: each file this branch changed
    (or every one, with `every`) with the room it has left, and how many there are."""
    if not near:
        return []
    if every:
        named = near
    else:
        named = {path: n for path, n in near.items() if changed is not None and path in changed}
    lines = []
    if named:
        whose = "" if every else ", changed on this branch"
        lines.append(
            f"Split before the {FAIL_LINES}-line cap (from {SPLIT_FROM_LINES} lines{whose}):"
        )
        for path, count in sorted(named.items(), key=lambda item: (-item[1], item[0])):
            lines.append(f"! {count:>4}  {path} ({FAIL_LINES - count} lines left)")
        lines.append(SPLIT_ADVICE)
    if not every:
        lines.append(
            f"{len(near)} file(s) in all have {SPLIT_FROM_LINES} to {FAIL_LINES} lines; "
            "`python scripts/check_file_size.py --near` lists them."
        )
    return lines


def report(counts: dict[str, int], changed: frozenset[str] | None, *, every: bool) -> None:
    over = sorted(((path, n) for path, n in counts.items() if n > FAIL_LINES), key=lambda i: -i[1])
    print(
        f"File size check ({len(counts)} files; split by job from {SPLIT_FROM_LINES}, "
        f"fail above {FAIL_LINES} lines)"
    )
    for path, lines in over:
        print(f"x {lines:>4}  {path} (baseline)")
    for line in advice(near_the_cap(counts), changed, every=every):
        print(line)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    parser.add_argument("--baseline", type=Path, default=BASELINE_FILE, help="baseline file")
    parser.add_argument(
        "--tighten", action="store_true", help="lower the baseline to today's counts (never raises)"
    )
    parser.add_argument(
        "--near", action="store_true", help=f"list every file from {SPLIT_FROM_LINES} lines"
    )
    arguments = parser.parse_args(argv)
    counts = measure(arguments.root)
    baseline = Baseline(arguments.baseline, "files", ("path",), "lines")
    relevant: dict[tuple[str, ...], int] = {
        (path,): count for path, count in counts.items() if count > FAIL_LINES
    }
    found = problems(compare(relevant, baseline.entries, arguments.tighten), counts)
    if arguments.tighten:
        if baseline.write(relevant):
            print(f"Baseline now lists {len(relevant)} file(s).")
    else:
        changed = None if arguments.near else changed_on_branch(arguments.root)
        report(counts, changed, every=arguments.near)
    for problem in found:
        print(problem, file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
