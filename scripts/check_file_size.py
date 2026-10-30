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
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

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


@dataclass(frozen=True, slots=True)
class Baselined:
    lines: int
    reason: str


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


def read_baseline(path: Path) -> dict[str, Baselined]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    baseline: dict[str, Baselined] = {}
    for entry in data.get("files", []):
        if not entry.get("reason", "").strip():
            message = f"{path.name}: {entry['path']} has no reason."
            raise ValueError(message)
        baseline[entry["path"]] = Baselined(lines=entry["lines"], reason=entry["reason"])
    return baseline


def problems(counts: dict[str, int], baseline: dict[str, Baselined]) -> list[str]:
    found: list[str] = []
    for path, lines in counts.items():
        listed = baseline.get(path)
        if listed is None:
            if lines > FAIL_LINES:
                found.append(
                    f"{path}: {lines} lines, over {FAIL_LINES}. Split it by concern; "
                    "the baseline accepts no new file."
                )
        elif lines > listed.lines:
            found.append(
                f"{path}: grew from {listed.lines} to {lines} lines. "
                "A file over the limit may not grow; move code out of it."
            )
        elif lines < listed.lines:
            found.append(
                f"{path}: shrank from {listed.lines} to {lines} lines. "
                f"Lower the baseline: {TIGHTEN_COMMAND}"
            )
    found.extend(
        f"{path}: listed in the baseline but gone. Remove it: {TIGHTEN_COMMAND}"
        for path in baseline
        if path not in counts
    )
    return found


def tightened(counts: dict[str, int], baseline: dict[str, Baselined]) -> dict[str, Baselined]:
    """The baseline with every number lowered to today's count; within-limit and gone files drop."""
    result: dict[str, Baselined] = {}
    for path, listed in baseline.items():
        lines = min(counts.get(path, 0), listed.lines)
        if lines > FAIL_LINES:
            result[path] = Baselined(lines=lines, reason=listed.reason)
    return result


def render_baseline(baseline: dict[str, Baselined], original: str) -> str:
    """Write the baseline back under its own header comment, largest file first."""
    header = [line for line in original.splitlines() if line.startswith("#")]
    blocks = [
        f'[[files]]\npath = "{path}"\nlines = {listed.lines}\nreason = "{listed.reason}"\n'
        for path, listed in sorted(baseline.items(), key=lambda item: (-item[1].lines, item[0]))
    ]
    return "\n".join(header) + "\n\n" + "\n".join(blocks)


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
    baseline = read_baseline(arguments.baseline)
    if arguments.tighten:
        original = arguments.baseline.read_text(encoding="utf-8")
        rewritten = render_baseline(tightened(counts, baseline), original)
        arguments.baseline.write_text(rewritten, encoding="utf-8", newline="\n")
        print(f"Baseline now lists {rewritten.count('[[files]]')} file(s).")
        return 0
    report(counts)
    found = problems(counts, baseline)
    for problem in found:
        print(problem, file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
