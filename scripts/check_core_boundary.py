"""Fail if DMW's core names a feature-specific library or model (processes as data).

The list lives in `scripts/core_boundary.toml`, which says why. Run from the repository
root (`just check-core-boundary`); `--root` checks another folder, which the guard's own
test uses. Standard library only.
"""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Final

RULES_FILE: Final = Path(__file__).with_name("core_boundary.toml")
TEXT_SUFFIXES: Final = frozenset(
    {".py", ".pyi", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".json", ".toml", ".md", ".css",
     ".html", ".sql", ".yaml", ".yml", ".ttl", ".rq", ".sparql"}
)


@dataclass(frozen=True, slots=True)
class Violation:
    path: Path
    line: int
    found: str


@dataclass(frozen=True, slots=True)
class Rules:
    roots: tuple[str, ...]
    skip_directories: frozenset[str]
    terms: re.Pattern[str]
    python_import: re.Pattern[str]
    exceptions: frozenset[tuple[str, str]]

    @classmethod
    def read(cls, path: Path) -> Rules:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        forbidden = data["forbidden"]
        terms = "|".join([
            *(re.escape(term) for term in forbidden["terms"]),
            *forbidden.get("patterns", []),
        ])
        modules = "|".join(re.escape(module) for module in forbidden["python_imports"])
        return cls(
            roots=tuple(data["roots"]),
            skip_directories=frozenset(data["skip_directories"]),
            terms=re.compile(terms, re.IGNORECASE),
            python_import=re.compile(rf"^\s*(?:from|import)\s+(?:{modules})(?:\.|\s|$)"),
            exceptions=frozenset(
                (entry["path"], entry["line"]) for entry in data.get("exceptions", [])
            ),
        )


def violations(repository: Path, rules: Rules) -> list[Violation]:
    found: list[Violation] = []
    for root in rules.roots:
        for path in sorted((repository / root).rglob("*")):
            if (
                not path.is_file()
                or path.suffix not in TEXT_SUFFIXES
                or rules.skip_directories.intersection(path.relative_to(repository).parts)
            ):
                continue
            path_match = rules.terms.search(path.relative_to(repository).as_posix())
            if path_match is not None:
                found.append(Violation(path.relative_to(repository), 1, path_match.group()))
            text = path.read_text(encoding="utf-8", errors="replace")
            for number, line in enumerate(text.splitlines(), start=1):
                if (path.relative_to(repository).as_posix(), line.strip()) in rules.exceptions:
                    continue
                match = rules.terms.search(line)
                if match is None and path.suffix in {".py", ".pyi"}:
                    match = rules.python_import.search(line)
                if match is not None:
                    found.append(
                        Violation(path.relative_to(repository), number, match.group().strip())
                    )
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    arguments = parser.parse_args(argv)
    rules = Rules.read(RULES_FILE)
    found = violations(arguments.root, rules)
    for violation in found:
        print(
            f"{violation.path.as_posix()}:{violation.line}: '{violation.found}' belongs in a "
            "project package or tool item; move it out of platform source "
            "and bind it as project data (scripts/core_boundary.toml)",
            file=sys.stderr,
        )
    if found:
        return 1
    print(f"Core boundary: no feature-specific names in {', '.join(rules.roots)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
