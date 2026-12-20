"""Fail if DMW's core names a feature-specific library or model (processes as data), or if
one project's genre words gain a use in DMW's code (counted by folder; counts only go down).

The lists live in `scripts/core_boundary.toml`, which says why; the genre words' counts in
`scripts/core_boundary_baseline.toml`. Run from the repository root (`just
check-core-boundary`); `--root` checks another folder, which the guard's own test uses;
`--tighten` records lower counts. Standard library and the scripts' own helpers only.
"""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from ratchet_baseline import Baseline, Key, compare
from tracked_files import base_text, changed_files

RULES_FILE: Final = Path(__file__).with_name("core_boundary.toml")
GENRE_BASELINE: Final = "scripts/core_boundary_baseline.toml"
TEXT_SUFFIXES: Final = frozenset(
    {".py", ".pyi", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".json", ".toml", ".md", ".css",
     ".html", ".sql", ".yaml", ".yml", ".ttl", ".rq", ".sparql"}
)
SHOWN_HITS: Final = 20


@dataclass(frozen=True, slots=True)
class Violation:
    path: Path
    line: int
    found: str


@dataclass(frozen=True, slots=True)
class GenreHit:
    path: str
    line: int
    form: str
    text: str
    """The line holding it, stripped (the path for a hit in the path, on line 0)."""


def _variants(form: str) -> list[str]:
    """`form` (lower case, `a_b` for a compound) as a whole word: lower and camelCase parts."""
    parts = form.split("_")
    camel = parts[0] + "".join(part.capitalize() for part in parts[1:])
    after = r"(?![a-zäöüß])"
    return [
        *{rf"(?<![A-Za-z]){re.escape(word)}{after}" for word in (form, camel)},
        re.escape(camel[0].upper() + camel[1:]) + after,
        rf"(?<![A-Za-z]){re.escape(form.upper())}(?![A-Za-z])",
    ]


def _normal(form: str) -> str:
    return form.replace("_", "").lower()


@dataclass(frozen=True, slots=True)
class Rules:
    roots: tuple[str, ...]
    skip_directories: frozenset[str]
    terms: re.Pattern[str]
    python_import: re.Pattern[str]
    exceptions: frozenset[tuple[str, str]]
    genre_roots: tuple[str, ...]
    genre_skip: tuple[str, ...]
    genre: re.Pattern[str]
    genre_stems: frozenset[str]
    instead: dict[str, str]
    """Each genre form, normalised, to the generic name DMW's code uses instead."""

    @classmethod
    def read(cls, path: Path) -> Rules:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        forbidden = data["forbidden"]
        terms = "|".join([
            *(re.escape(term) for term in forbidden["terms"]),
            *forbidden.get("patterns", []),
        ])
        modules = "|".join(re.escape(module) for module in forbidden["python_imports"])
        forms = sorted((form for word in data["genre"] for form in word["forms"]), key=len)
        return cls(
            roots=tuple(data["roots"]),
            skip_directories=frozenset(data["skip_directories"]),
            terms=re.compile(terms, re.IGNORECASE),
            python_import=re.compile(
                rf"^\s*(?:from|import)\s+(?:{modules})(?:\.|\s|$)", re.MULTILINE
            ),
            exceptions=frozenset(
                (entry["path"], entry["line"]) for entry in data.get("exceptions", [])
            ),
            genre_roots=tuple(data["genre_roots"]),
            genre_skip=tuple(data["genre_skip"]),
            genre=re.compile("|".join(v for form in reversed(forms) for v in _variants(form))),
            genre_stems=frozenset(stem for f in forms for stem in (f, _normal(f))),
            instead={_normal(f): word["instead"] for word in data["genre"] for f in word["forms"]},
        )


def _texts(repository: Path, roots: tuple[str, ...], rules: Rules) -> Iterator[tuple[str, str]]:
    """Each text file under `roots` outside the skipped folders: its path and its text."""
    for root in roots:
        for path in sorted((repository / root).rglob("*")):
            relative = path.relative_to(repository)
            if (
                path.is_file()
                and path.suffix in TEXT_SUFFIXES
                and not rules.skip_directories.intersection(relative.parts)
            ):
                yield relative.as_posix(), path.read_text(encoding="utf-8", errors="replace")


def violations(repository: Path, rules: Rules) -> list[Violation]:
    found: list[Violation] = []
    for relative, text in _texts(repository, rules.roots, rules):
        path_match = rules.terms.search(relative)
        if path_match is not None:
            found.append(Violation(Path(relative), 1, path_match.group()))
        python = relative.endswith((".py", ".pyi"))
        if rules.terms.search(text) is None and not (python and rules.python_import.search(text)):
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            if (relative, line.strip()) in rules.exceptions:
                continue
            match = rules.terms.search(line)
            if match is None and python:
                match = rules.python_import.search(line)
            if match is not None:
                found.append(Violation(Path(relative), number, match.group().strip()))
    return found


def _may_hold(text: str, rules: Rules) -> bool:
    """A fast substring test first: the whole-word pattern alone takes seconds per run."""
    lowered = text.lower()
    return any(stem in lowered for stem in rules.genre_stems)


def _file_hits(relative: str, text: str, rules: Rules) -> list[GenreHit]:
    hits = [GenreHit(relative, 0, form, relative) for form in rules.genre.findall(relative)]
    if _may_hold(text, rules):
        for number, line in enumerate(text.splitlines(), start=1):
            if _may_hold(line, rules):
                hits.extend(
                    GenreHit(relative, number, form, line.strip())
                    for form in rules.genre.findall(line)
                )
    return hits


def genre_hits(repository: Path, rules: Rules) -> list[GenreHit]:
    """Every genre-word occurrence under the genre roots; one in a file's path is on line 0."""
    skipped = tuple(f"{skip}/" for skip in rules.genre_skip)
    return [
        hit
        for relative, text in _texts(repository, rules.genre_roots, rules)
        if not relative.startswith(skipped)
        for hit in _file_hits(relative, text, rules)
    ]


def _new_hits(repository: Path, rules: Rules, hits: list[GenreHit]) -> list[GenreHit]:
    """`hits` less those its file held at the merge base, matched by line text; a file whose
    base is unknown keeps all its hits."""
    new: list[GenreHit] = []
    for path in dict.fromkeys(hit.path for hit in hits):
        base = base_text(repository, path)
        held = Counter((h.form, h.text) for h in _file_hits(path, base or "", rules) if base)
        for hit in (hit for hit in hits if hit.path == path):
            if held[(hit.form, hit.text)] > 0:
                held[(hit.form, hit.text)] -= 1
            else:
                new.append(hit)
    return new


def _folder(path: str) -> str:
    return path.rpartition("/")[0]


def _explained(rules: Rules, shown: list[GenreHit]) -> list[str]:
    """One line per genre word among `shown`: whose word it is and what DMW says instead."""
    words: dict[str, dict[str, None]] = {}
    for hit in shown:
        words.setdefault(rules.instead[_normal(hit.form)], {})[hit.form] = None
    return [
        f"{', '.join(map(repr, forms))}: one project's name for its documents or their parts. "
        f"DMW's code uses a generic name instead ({instead}), with the kind taken from the "
        "project (its segment types, Workflow parameters); the project's own texts belong in "
        "its content."
        for instead, forms in words.items()
    ]


def check_genre(repository: Path, rules: Rules, *, tighten: bool) -> list[str]:
    """The genre-word failures, as messages; with `tighten`, lower counts are recorded first."""
    hits = genre_hits(repository, rules)
    counts: Counter[Key] = Counter((_folder(hit.path),) for hit in hits)
    baseline = Baseline(repository / GENRE_BASELINE, "folders", ("folder",), "count")
    changes = compare(counts, baseline.entries, tighten)
    if tighten:
        baseline.write(counts)
    changed = changed_files(repository) if changes else None
    messages: list[str] = []
    for change in changes:
        (folder,) = change.key
        heading = f"{folder}: {change.before or 0} -> {change.after} genre words ({GENRE_BASELINE})"
        if change.after < (change.before or 0):
            messages.append(
                f"{heading}: fewer, good; record it with "
                "`python scripts/check_core_boundary.py --tighten`."
            )
            continue
        candidates = [
            hit
            for hit in hits
            if _folder(hit.path) == folder and (changed is None or hit.path in changed)
        ]
        shown = _new_hits(repository, rules, candidates)[:SHOWN_HITS]
        lines = [f"  {hit.path}:{hit.line}: '{hit.form}'" for hit in shown]
        messages.append("\n".join([heading, *lines, *_explained(rules, shown)]))
    grown = sum(c.after - (c.before or 0) for c in changes if c.after > (c.before or 0))
    if grown and sum((c.before or 0) - c.after for c in changes) >= 0:
        messages.append(
            f"The total did not grow ({counts.total()} now): if files moved, move each count "
            f"in {GENRE_BASELINE} to the new folder's row and keep its reason; --tighten "
            "records only lower counts."
        )
    return messages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    parser.add_argument("--tighten", action="store_true", help="record lower genre counts")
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
    genre = check_genre(arguments.root, rules, tighten=arguments.tighten)
    for message in genre:
        print(message, file=sys.stderr)
    if found or genre:
        return 1
    print(
        f"Core boundary: no feature-specific names in {', '.join(rules.roots)}; "
        f"genre words in {', '.join(rules.genre_roots)} within their baseline."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
