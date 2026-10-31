"""Keep source files small and modular: one size rule for every package's code, as a ratchet.

A hand-written file warns above 400 lines and fails above 500 (AGENTS.md, "Code organisation"):
Python anywhere, and the TypeScript and CSS of the web app and the connector (`AREAS`, the one
table of where the rule applies). Files that were already over 500 when the check was added
are listed in `scripts/file_size_baseline.toml`, each with a reason. A new file may not go over
the limit, and a listed file may not grow. The list only shrinks: when a listed file gets
shorter, `--tighten` lowers its number (and drops it once it is within the limit).

Run from the repository root (`just check-file-size`); `--root` checks another folder, which
the guard's own test uses. Standard library only.
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

from ratchet_baseline import Baseline, Baselined, Change, compare

BASELINE_FILE: Final = Path(__file__).with_name("file_size_baseline.toml")
WARN_LINES: Final = 400
FAIL_LINES: Final = 500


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


def checked(relative: PurePosixPath) -> bool:
    """Whether the rule applies to a file, by `AREAS`."""
    return any(
        relative.suffix in area.suffixes
        and (area.folder == "." or relative.is_relative_to(area.folder))
        for area in AREAS
    )


def measure(repository: Path) -> dict[str, int]:
    """Line count of every hand-written file the rule applies to, keyed by its POSIX path from
    the root."""
    counts: dict[str, int] = {}
    for folder, directories, files in os.walk(repository):
        here = PurePosixPath(Path(folder).relative_to(repository).as_posix())
        directories[:] = sorted(
            name
            for name in directories
            if name not in SKIPPED_DIRECTORIES and str(here / name) not in GENERATED_DIRECTORIES
        )
        for name in files:
            relative = here / name
            if checked(relative):
                text = (repository / relative).read_text(encoding="utf-8", errors="replace")
                counts[str(relative)] = len(text.splitlines())
    return dict(sorted(counts.items()))


def problems(changes: list[Change], counts: dict[str, int]) -> list[str]:
    found = []
    for change in changes:
        path = change.key[0]
        before = change.before
        lines = counts.get(path, 0)
        if before is None:
            found.append(
                f"{path}: {lines} lines, over {FAIL_LINES}. Split it by concern; "
                "the baseline accepts no new file."
            )
        elif lines > before:
            found.append(
                f"{path}: grew from {before} to {lines} lines. "
                "A file over the limit may not grow; move code out of it."
            )
        elif path not in counts:
            found.append(
                f"{path}: listed in the baseline but gone. Remove it: {TIGHTEN_COMMAND}"
            )
        else:
            found.append(
                f"{path}: shrank from {before} to {lines} lines. "
                f"Lower the baseline: {TIGHTEN_COMMAND}"
            )
    return found


def report(counts: dict[str, int]) -> None:
    largest = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:10]
    print(
        f"File size check ({len(counts)} files; warn above {WARN_LINES}, "
        f"fail above {FAIL_LINES} lines)"
    )
    for path, lines in largest:
        marker = "x" if lines > FAIL_LINES else "!" if lines > WARN_LINES else " "
        print(f"{marker} {lines:>4}  {path}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    parser.add_argument("--baseline", type=Path, default=BASELINE_FILE, help="baseline file")
    parser.add_argument(
        "--tighten", action="store_true", help="lower the baseline to today's counts (never raises)"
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
        report(counts)
    for problem in found:
        print(problem, file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
