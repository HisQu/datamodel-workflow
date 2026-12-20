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
import unicodedata
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from ratchet_baseline import Baseline, Key, compare
from tracked_files import base_text, changed_files, tracked_files, untracked_files

RULES_FILE: Final = Path(__file__).with_name("core_boundary.toml")
GENRE_BASELINE: Final = "scripts/core_boundary_baseline.toml"
TEXT_SUFFIXES: Final = frozenset(
    {".py", ".pyi", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".json", ".toml", ".md", ".css",
     ".html", ".sql", ".yaml", ".yml", ".ttl", ".rq", ".sparql"}
)
SHOWN_HITS: Final = 20
SEPARATOR: Final = "[-_ ]?"
JOINED: Final = str.maketrans("", "", "-_ ")
SKETCHED: Final = str.maketrans("", "", "-_ \u0308")
"""For the fast first test: case, separators and a decomposed umlaut's diaeresis dropped."""


@dataclass(frozen=True, slots=True)
class Violation:
    path: Path
    line: int
    found: str


@dataclass(frozen=True, slots=True)
class GenreHit:
    path: str
    """The file, or for a hit in a folder's name that folder."""
    line: int
    """0 for a hit in a file's or folder's name."""
    form: str
    text: str
    """The line holding it, stripped (the path for a hit in a name)."""


def _pattern(form: str) -> str:
    """`form` (lower case; `a_b` a compound, written ab, a_b, a-b, a b, aB or AB) as a whole
    word: lower case after a non-letter, Capitalised anywhere (a camelCase part), or UPPER."""
    parts = form.split("_")
    rest = "".join(f"{SEPARATOR}[{p[0]}{p[0].upper()}]{re.escape(p[1:])}" for p in parts[1:])
    first = f"(?:(?<![A-Za-z]){re.escape(parts[0])}|{re.escape(parts[0].capitalize())})"
    upper = SEPARATOR.join(re.escape(part.upper()) for part in parts)
    return rf"{first}{rest}(?![a-zäöüß])|(?<![A-Za-z]){upper}(?![A-Za-z])"


def _normal(text: str) -> str:
    """`text` lower case and NFC, without the separators and diaereses a compound may hold."""
    return unicodedata.normalize("NFC", text).lower().translate(JOINED)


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
            genre=re.compile("|".join(_pattern(form) for form in reversed(forms))),
            genre_stems=frozenset(_ascii_stem(form) for form in forms),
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


def _ascii_stem(form: str) -> str:
    joined = form.replace("_", "")
    return joined[: next((i for i, c in enumerate(joined) if not c.isascii()), len(joined))]


def _may_hold(text: str, rules: Rules) -> bool:
    """A fast substring test first: the whole-word pattern alone takes seconds per run."""
    sketched = text.lower().translate(SKETCHED)
    return any(stem in sketched for stem in rules.genre_stems)


def _found(text: str, rules: Rules) -> list[str]:
    if not _may_hold(text, rules):
        return []
    return rules.genre.findall(text if text.isascii() else unicodedata.normalize("NFC", text))


def _skipped(path: str, rules: Rules) -> bool:
    return rules.skip_directories.intersection(path.split("/")) != set() or any(
        path == skip or path.startswith(f"{skip}/") for skip in rules.genre_skip
    )


def genre_files(repository: Path, rules: Rules) -> list[str]:
    """Every file Git tracks, or a working tree holds untracked, under the genre roots."""
    roots = tuple(f"{root}/" for root in rules.genre_roots)
    listed = {*tracked_files(repository), *untracked_files(repository)}
    return sorted(path for path in listed if path.startswith(roots) and not _skipped(path, rules))


def _file_hits(path: str, text: str, rules: Rules) -> list[GenreHit]:
    hits = [GenreHit(path, 0, form, path) for form in _found(path.rpartition("/")[2], rules)]
    if _may_hold(text, rules):
        for number, line in enumerate(text.splitlines(), start=1):
            hits.extend(GenreHit(path, number, form, line.strip()) for form in _found(line, rules))
    return hits


def genre_hits(repository: Path, rules: Rules, files: list[str]) -> list[GenreHit]:
    """Every genre-word occurrence in `files` (a UTF-8 text of any type) and their names; a
    folder's name counts once, as a hit of that folder in its parent's row."""
    parts = [path.split("/") for path in files]
    folders = sorted({"/".join(split[:end]) for split in parts for end in range(1, len(split))})
    hits = [
        GenreHit(folder, 0, form, folder)
        for folder in folders
        for form in _found(folder.rpartition("/")[2], rules)
    ]
    for path in files:
        try:
            text = (repository / path).read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        hits.extend(_file_hits(path, text, rules))
    return hits


def _folder(path: str) -> str:
    return path.rpartition("/")[0]


def _new_hits(
    repository: Path, rules: Rules, hits: list[GenreHit], files: list[str]
) -> tuple[list[GenreHit], bool]:
    """`hits` less those that were there at the merge base, matched by line text, and whether
    some base was unknown (all of that file's hits are kept then). A folder's own hits are new
    when every file under it changed."""
    changed = changed_files(repository)
    listed = set(files)
    new: list[GenreHit] = []
    unknown = changed is None
    for path in dict.fromkeys(hit.path for hit in hits):
        mine = [hit for hit in hits if hit.path == path]
        if path not in listed:
            under = [file for file in files if file.startswith(f"{path}/")]
            new += mine if changed is None or set(under) <= changed else []
            continue
        if changed is not None and path not in changed:
            continue
        base = base_text(repository, path)
        unknown = unknown or base is None
        held = Counter((hit.form, hit.text) for hit in _file_hits(path, base or "", rules))
        for hit in mine:
            if held[(hit.form, hit.text)] > 0:
                held[(hit.form, hit.text)] -= 1
            else:
                new.append(hit)
    return new, unknown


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
    files = genre_files(repository, rules)
    hits = genre_hits(repository, rules, files)
    counts: Counter[Key] = Counter((_folder(hit.path),) for hit in hits)
    baseline = Baseline(repository / GENRE_BASELINE, "folders", ("folder",), "count")
    changes = compare(counts, baseline.entries, tighten)
    messages: list[str] = []
    for change in changes:
        (folder,) = change.key
        heading = f"{folder}: {change.before or 0} -> {change.after} genre words ({GENRE_BASELINE})"
        if change.after < (change.before or 0):
            messages.append(
                f"{heading}: fewer, good; record it with `python scripts/check_core_boundary.py "
                "--tighten` and lower its ceiling in scripts/owner_map.toml [baselines]."
            )
            continue
        grown = [hit for hit in hits if _folder(hit.path) == folder]
        shown, unknown = _new_hits(repository, rules, grown, files)
        lines = [f"  {hit.path}:{hit.line}: '{hit.form}'" for hit in shown[:SHOWN_HITS]]
        if unknown:
            lines.append("  (the merge base is unknown here: some hits listed may be old)")
        messages.append("\n".join([heading, *lines, *_explained(rules, shown)]))
    rose = sum(c.after - (c.before or 0) for c in changes if c.after > (c.before or 0))
    if rose and sum((c.before or 0) - c.after for c in changes) >= 0:
        messages.append(
            f"The total did not grow ({counts.total()} now): if files moved, move each count "
            f"in {GENRE_BASELINE} to the new folder's row and keep its reason; --tighten "
            "records only lower counts."
        )
    if tighten and not baseline.write(counts):
        messages.append("--tighten recorded nothing: a count grew (above).")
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
