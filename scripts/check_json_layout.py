"""Fail if a JSON file Git tracks or would track is not in the readable layout (Q-133).

On a working tree, "would track" is a file Git neither tracks nor ignores: a new file fails
before its `git add`. A gate's archive holds only what Git tracks.

The layout is the one `dmw.kernel.json_forms.readable` writes: two-space indent, sorted keys,
a container of scalars on one line when it fits in 100 columns, `[]` and `{}`, one trailing
newline. Files another tool owns, or whose bytes are a stored identity, are listed in
`scripts/json_layout.toml` with the reason. An exclusion that matches no file fails too, so
the list only shrinks.

Run from the repository root (`just check-json-layout`); `--root` checks another Git
checkout, which the check's own test uses. `--fix` rewrites each failing file in the layout.
It runs on bare Python, the layout's writer read from the server's source: the gate's quick
checks run it on the builder's PC before anything is submitted.
"""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

ROOT: Final = Path(__file__).resolve().parent.parent
RULES_FILE: Final = Path(__file__).with_name("json_layout.toml")

if str(ROOT / "server" / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "server" / "src"))

from dmw.kernel.json_forms.readable import readable_json_bytes  # noqa: E402 - from the source above
from tracked_files import (  # noqa: E402
    GATE_TRACKED_FILES as GATE_TRACKED_FILES,
    tracked_files,
    untracked_files,
)


@dataclass(frozen=True, slots=True)
class Exclusion:
    pattern: str
    reason: str


@dataclass(frozen=True, slots=True)
class Finding:
    path: str
    problem: str


def exclusions(rules_file: Path) -> tuple[Exclusion, ...]:
    data = tomllib.loads(rules_file.read_text(encoding="utf-8"))
    return tuple(Exclusion(entry["pattern"], entry["reason"]) for entry in data["excluded"])


def tracked_json_files(root: Path) -> list[str]:
    """The JSON files Git tracks, and on a working tree those it would track: a new file fails
    before its `git add` (untracked_files)."""
    names = {*tracked_files(root), *untracked_files(root)}
    return sorted(name for name in names if name.endswith(".json"))


def layout_problem(content: bytes) -> str | None:
    try:
        value = json.loads(content)
    except ValueError as error:
        return f"not JSON: {error}"
    expected = readable_json_bytes(value)
    if content == expected:
        return None
    actual_lines = content.decode("utf-8", errors="replace").splitlines()
    for number, (actual, wanted) in enumerate(
        zip(actual_lines, expected.decode().splitlines(), strict=False), 1
    ):
        if actual != wanted:
            return f"line {number} should read {wanted.strip()[:80]!r}"
    return "line endings or the trailing newline differ"


def check(
    root: Path, rules: tuple[Exclusion, ...], *, fix: bool
) -> tuple[list[Finding], list[Exclusion]]:
    files = tracked_json_files(root)
    used: set[str] = set()
    findings: list[Finding] = []
    for name in files:
        matched = [rule.pattern for rule in rules if PurePosixPath(name).full_match(rule.pattern)]
        if matched:
            used.update(matched)
            continue
        path = root / name
        problem = layout_problem(path.read_bytes())
        if problem is None:
            continue
        if fix and not problem.startswith("not JSON"):
            path.write_bytes(readable_json_bytes(json.loads(path.read_bytes())))
            continue
        findings.append(Finding(name, problem))
    return findings, [rule for rule in rules if rule.pattern not in used]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--rules", type=Path, default=RULES_FILE)
    parser.add_argument("--fix", action="store_true", help="rewrite failing files in the layout")
    arguments = parser.parse_args()
    findings, unused = check(arguments.root, exclusions(arguments.rules), fix=arguments.fix)
    for finding in findings:
        sys.stderr.write(f"{finding.path}: {finding.problem}\n")
    for rule in unused:
        sys.stderr.write(
            f"{arguments.rules.name}: exclusion {rule.pattern!r} matches no file; remove it\n"
        )
    if findings or unused:
        sys.stderr.write(
            f"{len(findings)} JSON files are not in the readable layout (Q-133). Write JSON with "
            "dmw.kernel.json_forms.readable_json_bytes or readableJsonText, or run "
            "`just check-json-layout --fix`.\n"
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
