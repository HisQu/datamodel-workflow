# ruff: noqa: T201
"""Every decision built ahead of its acceptance has one row in docs/provisional-register.toml, and
code cites it only by the row's ID (SC-3, SRD-12, WEB-12: 541 markers with no register, many of
them citing ADRs accepted weeks before).

A row under `[[open]]` names the decision, its date, who closes it (Johannes or the orchestrator)
and what closes it. Code cites it as `PRV-001`; one decision may have many markers. When the
decision is accepted or dropped, its markers go and its row moves to `[[closed]]`, so an ID is
never used twice. The check fails both ways: a cited ID that is not open, and an open row that
nothing cites. It also fails on the word itself in code, so a decision cannot be marked without
a row. The paths in `OUTSIDE` are not read, each for its reason.

Run from the repository root (`just check-provisional`); `--root` checks another tree.
Standard library only.
"""

from __future__ import annotations

import argparse
import datetime
import re
import sys
import tomllib
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

from tracked_files import tracked_files

REGISTER: Final = "docs/provisional-register.toml"
OWNERS: Final = frozenset({"Johannes", "orchestrator"})
OPEN_FIELDS: Final = ("id", "date", "owner", "decision", "source", "exit")
CLOSED_FIELDS: Final = ("id", "closed", "by")
ID: Final = re.compile(r"PRV-\d{3}")
CITED: Final = re.compile(r"(?<![\w-])PRV-\d{3}(?!\d)")
WORD: Final = re.compile(r"\bprovisional(?:ly)?\b", re.IGNORECASE)
# Names that hold the word and mark nothing; they are read past before the word is looked for.
NAMES: Final = re.compile(r"check[-_]provisional|provisional-register", re.IGNORECASE)
SHIPPED_ONTOLOGY: Final = (
    "The ontology the server ships, released with versions and read by its SHA-256 "
    "(released-ontologies.toml)."
)
OUTSIDE: Final = {
    "docs/**": "Documents: the register lives here; the specs' own wording is a docs package.",
    "server/seed/**": "Stored content with versions: a change is a library update on live.",
    "server/src/dmw/content/process/graph/dmw-process.ttl": SHIPPED_ONTOLOGY,
    "server/src/dmw/kernel/dmw-terms.ttl": SHIPPED_ONTOLOGY,
    "server/tests/seeding/rg-abox-view-*.json": "An earlier revision of RG's stored seed item, "
    "read as it was.",
    "frontend/src/vendor/**": "A pinned copy of another repository, checked against its pin.",
    "schema/**": "Generated from the server (check-generated).",
    "frontend/src/api/generated/**": "Generated (check-generated).",
    "connector/src/protocol/generated/**": "Generated (check-generated).",
    "connector/src/config/generated/**": "Generated (check-generated).",
    "frontend/docs/ui-primitives.md": "Generated from the components' comments (code-map).",
    "scripts/owner_map.toml": "Names this concern, `docs.provisional`.",
    "scripts/check_provisional.py": "This check: it names the word it looks for.",
    "server/tests/setup/test_check_provisional.py": "This check's test.",
}


@dataclass(frozen=True, slots=True)
class Register:
    """The open decisions' IDs and the closed ones' with their closing dates; and its faults."""

    open_ids: frozenset[str]
    closed: dict[str, datetime.date]
    faults: tuple[str, ...]


def read_register(path: Path) -> Register:
    """The register's rows, and what is wrong with them: a missing or empty field, an ID out of
    form or used twice, an owner other than Johannes or the orchestrator."""
    table = tomllib.loads(path.read_text(encoding="utf-8"))
    faults: list[str] = []
    seen: dict[str, int] = defaultdict(int)
    open_ids: set[str] = set()
    closed: dict[str, datetime.date] = {}
    for kind, fields in (("open", OPEN_FIELDS), ("closed", CLOSED_FIELDS)):
        for row in table.get(kind, []):
            name = str(row.get("id", "?"))
            missing = [field for field in fields if row.get(field) in (None, "")]
            if missing:
                faults.append(f"{REGISTER}: {kind} {name} lacks {', '.join(missing)}")
            if not ID.fullmatch(name):
                faults.append(f"{REGISTER}: {kind} {name}: an ID is PRV- and three digits")
            date = row.get("date" if kind == "open" else "closed")
            if date is not None and not isinstance(date, datetime.date):
                faults.append(f"{REGISTER}: {kind} {name}: the date is a TOML date (2026-12-20)")
            if kind == "open" and row.get("owner") not in OWNERS:
                faults.append(f"{REGISTER}: {name}: the owner is Johannes or orchestrator")
            seen[name] += 1
            if kind == "open":
                open_ids.add(name)
            elif isinstance(date, datetime.date):
                closed[name] = date
    faults += [
        f"{REGISTER}: {name} is used {count} times" for name, count in seen.items() if count > 1
    ]
    return Register(frozenset(open_ids), closed, tuple(faults))


def outside(relative: str) -> bool:
    return any(PurePosixPath(relative).full_match(pattern) for pattern in OUTSIDE)


def findings(root: Path) -> list[str]:
    """One line per fault: in the register, a cited ID that is not open, an open row nothing
    cites, and a line of code that says "provisional" instead of citing a row."""
    register = read_register(root / REGISTER)
    found = list(register.faults)
    cited: set[str] = set()
    for relative in tracked_files(root):
        if outside(relative):
            continue
        try:
            text = (root / relative).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # Binary, or deleted in the working tree.
        for at, line in enumerate(text.splitlines(), 1):
            if WORD.search(NAMES.sub("", line)):
                found.append(
                    f'{relative}:{at}: says "provisional"; give the decision a row in '
                    f"{REGISTER} and cite its ID"
                )
            for name in CITED.findall(line):
                cited.add(name)
                if name in register.closed:
                    found.append(
                        f"{relative}:{at}: {name} was closed on {register.closed[name]}; "
                        "the marker goes"
                    )
                elif name not in register.open_ids:
                    found.append(f"{relative}:{at}: {name} is not in {REGISTER}")
    found += [
        f"{REGISTER}: {name} is open but no code cites it; close it or cite it"
        for name in sorted(register.open_ids - cited)
    ]
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    arguments = parser.parse_args(argv)
    found = findings(arguments.root)
    for line in found:
        print(line, file=sys.stderr)
    if not found:
        register = read_register(arguments.root / REGISTER)
        print(f"Provisional decisions: {len(register.open_ids)} open, each cited by its ID.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
