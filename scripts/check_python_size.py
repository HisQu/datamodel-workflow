"""Keep Python files small and modular: the size rule of the TypeScript packages, as a ratchet.

A hand-written file warns above 400 lines and fails above 500 (AGENTS.md, "Code
organisation"; `connector/scripts/check-file-size.mjs` and `frontend/scripts/check-file-size.cjs`
are the same rule for TypeScript). Files that were already over 500 when the check was added
are listed in `scripts/python_size_baseline.toml`, each with a reason. A new file may not go over
the limit, and a listed file may not grow. The list only shrinks: when a listed file gets
shorter, `--tighten` lowers its number (and drops it once it is within the limit).

Run from the repository root (`just check-python-size`); `--root` checks another folder, which
the guard's own test uses. Standard library only.
"""

from __future__ import annotations

import argparse
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Final

BASELINE_FILE: Final = Path(__file__).with_name("python_size_baseline.toml")
WARN_LINES: Final = 400
FAIL_LINES: Final = 500
# Folders that hold no hand-written source: environments, caches, build output, generated code,
# upstream files a seed carries pinned (`hosted-sources`) and local scratch (`.local` is
# git-ignored).
SKIPPED_DIRECTORIES: Final = frozenset(
    {
        ".git",
        ".local",
        ".venv",
        "node_modules",
        "__pycache__",
        "dist",
        "generated",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".import_linter_cache",
        "hosted-sources",
    }
)
TIGHTEN_COMMAND: Final = "python scripts/check_python_size.py --tighten"


@dataclass(frozen=True, slots=True)
class Baselined:
    lines: int
    reason: str


def measure(repository: Path) -> dict[str, int]:
    """Line count of every hand-written Python file, keyed by its POSIX path from the root."""
    counts: dict[str, int] = {}
    for path in sorted(repository.rglob("*.py")):
        relative = path.relative_to(repository)
        if SKIPPED_DIRECTORIES.intersection(relative.parts):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        counts[relative.as_posix()] = len(text.splitlines())
    return counts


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
        f"Python file size check ({len(counts)} files; warn above {WARN_LINES}, "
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
