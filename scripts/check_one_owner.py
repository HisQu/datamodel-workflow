"""One job, one owner: fail when a rule that has an owner is written again elsewhere.

Two rules of the one-owner audit's check C-6 (`.local/ux-review/one-owner-audit/report.md`):

- `child-environment`: only `connector/src/childProcess/` builds a child process's
  environment. Anywhere else, the connector's whole `process.env` (passed, spread or used as
  a default, not one variable read by name) is a finding. `config/` reads the environment.
- `sparql-guard`: only `dmw.data.sparql_guard` decides which SPARQL may run. A regular
  expression that names `SERVICE`, or a `"SERVICE"` keyword constant, elsewhere is a finding.

Today's sites are listed in `scripts/one_owner_baseline.toml`, each with a reason; a listed
file may not gain sites, and the list only shrinks. Run from the repository root
(`just check-one-owner`); `--root` checks another folder, which the check's own test uses.
Standard library only.
"""

from __future__ import annotations

import argparse
import ast
import os
import re
import sys
import tomllib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

BASELINE_FILE: Final = Path(__file__).with_name("one_owner_baseline.toml")
SKIPPED_DIRECTORIES: Final = frozenset(
    {".git", ".local", ".venv", "node_modules", "__pycache__", "dist", "generated", "tests", "test"}
)

_WHOLE_ENVIRONMENT: Final = re.compile(r"\bprocess\.env\b(?!\s*(?:\[|\??\.))")
# The word, also right after a regex escape such as `\b` or `\s`.
_SERVICE_WORD: Final = re.compile(r"(?:(?<![A-Za-z])|(?<=\\[A-Za-z]))service(?![A-Za-z])", re.IGNORECASE)
_REGEX_LITERAL: Final = re.compile(r"(?<![\w)\]\"'`])/((?:[^/\\\n\[]|\\.|\[(?:[^\]\\\n]|\\.)*\])+)/[dgimsuy]*")
_REGEX_CONSTRUCTOR: Final = re.compile(r"\bRegExp\(\s*([\"'`])((?:[^\\]|\\.)*?)\1")
_PYTHON_REGEX_CALLS: Final = frozenset(
    {"compile", "match", "fullmatch", "search", "sub", "subn", "findall", "finditer", "split"}
)


@dataclass(frozen=True, slots=True)
class Rule:
    name: str
    roots: tuple[str, ...]
    owners: tuple[str, ...]
    fix: str
    sites: Callable[[Path], Iterator[int]]


def _code_lines(path: Path) -> Iterator[tuple[int, str]]:
    """TypeScript lines that are not comment lines."""
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.lstrip().startswith(("*", "/*", "//")):
            yield number, line


def whole_environment_sites(path: Path) -> Iterator[int]:
    if path.suffix == ".ts":
        yield from (number for number, line in _code_lines(path) if _WHOLE_ENVIRONMENT.search(line))


def service_pattern_sites(path: Path) -> Iterator[int]:
    if path.suffix == ".py":
        yield from _python_service_sites(path)
    elif path.suffix in {".ts", ".tsx", ".mjs"}:
        for number, line in _code_lines(path):
            bodies = [match[1] for match in _REGEX_LITERAL.finditer(line)]
            bodies += [match[2] for match in _REGEX_CONSTRUCTOR.finditer(line)]
            if any(_SERVICE_WORD.search(body) for body in bodies):
                yield number


def _python_service_sites(path: Path) -> Iterator[int]:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node.value == "SERVICE":  # a keyword list; lower case is ordinary text
                yield node.lineno
        elif isinstance(node, ast.Call):
            function = node.func
            name = function.attr if isinstance(function, ast.Attribute) else ""
            patterns = [node.args[0]] if name in _PYTHON_REGEX_CALLS and node.args else []
            patterns += [keyword.value for keyword in node.keywords if keyword.arg == "pattern"]
            if any(
                isinstance(pattern, ast.Constant)
                and isinstance(pattern.value, str)
                and _SERVICE_WORD.search(pattern.value)
                for pattern in patterns
            ):
                yield node.lineno


RULES: Final = (
    Rule(
        name="child-environment",
        roots=("connector/src",),
        owners=("connector/src/childProcess/", "connector/src/config/"),
        fix="build it with childEnvironment(policy) from connector/src/childProcess/environment.ts",
        sites=whole_environment_sites,
    ),
    Rule(
        name="sparql-guard",
        roots=("server/src", "connector/src", "frontend/src", "tools", "scripts"),
        # This check names the pattern it looks for.
        owners=("server/src/dmw/data/sparql_guard.py", "scripts/check_one_owner.py"),
        fix="call federation_problem or update_is_refused from dmw.data.sparql_guard",
        sites=service_pattern_sites,
    ),
)


def find(repository: Path) -> dict[tuple[str, str], list[int]]:
    """Every site of every rule outside its owners, keyed by rule name and POSIX path."""
    found: dict[tuple[str, str], list[int]] = {}
    for rule in RULES:
        for root in rule.roots:
            for path in _files(repository / root):
                relative = path.relative_to(repository).as_posix()
                if not relative.startswith(rule.owners) and (lines := list(rule.sites(path))):
                    found[rule.name, relative] = lines
    return found


def _files(root: Path) -> Iterator[Path]:
    """The files under `root`, never descending into a skipped folder."""
    for directory, folders, files in os.walk(root):
        folders[:] = [folder for folder in folders if folder not in SKIPPED_DIRECTORIES]
        yield from (Path(directory, file) for file in files)


def read_baseline(path: Path) -> Counter[tuple[str, str]]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    baseline: Counter[tuple[str, str]] = Counter()
    for entry in data.get("sites", []):
        if not entry.get("reason", "").strip():
            message = f"{path.name}: {entry['rule']} {entry['path']} has no reason."
            raise ValueError(message)
        baseline[entry["rule"], entry["path"]] = entry["count"]
    return baseline


def problems(found: dict[tuple[str, str], list[int]], baseline: Counter[tuple[str, str]]) -> list[str]:
    fixes = {rule.name: rule.fix for rule in RULES}
    result: list[str] = []
    for (rule, path), lines in sorted(found.items()):
        listed = baseline.get((rule, path), 0)
        if len(lines) > listed:
            where = ", ".join(f"{path}:{line}" for line in lines)
            result.append(f"[{rule}] {where}: {fixes[rule]} (baseline allows {listed}).")
        elif len(lines) < listed:
            result.append(
                f"[{rule}] {path}: {len(lines)} site(s), the baseline lists {listed}. "
                "Lower it in scripts/one_owner_baseline.toml."
            )
    result.extend(
        f"[{rule}] {path}: listed in the baseline but clean. Remove it from "
        "scripts/one_owner_baseline.toml."
        for (rule, path) in sorted(baseline)
        if (rule, path) not in found
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    parser.add_argument("--baseline", type=Path, default=BASELINE_FILE, help="baseline file")
    arguments = parser.parse_args(argv)
    found = find(arguments.root)
    reported = problems(found, read_baseline(arguments.baseline))
    for problem in reported:
        print(problem, file=sys.stderr)
    if not reported:
        print(f"One owner: {', '.join(rule.name for rule in RULES)} clean beyond the baseline.")
    return 1 if reported else 0


if __name__ == "__main__":
    sys.exit(main())
