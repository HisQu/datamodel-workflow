"""The owner map in docs/code-map.md: for each concern, the one place that owns it.

The rows are written in `scripts/owner_map.toml` (its header says what each field means); the
things a row must claim are found in the tree, so a new one cannot go unowned:

- folders: the repository's top-level folders;
- routes: the route groups under `server/src/dmw/api/routes` (packages and modules);
- stores: the prefixes of the server's MongoDB collections, read from module-level constants
  named `…COLLECTION` or `…COLLECTION_NAME` and from `document_collection("…")` calls with a
  literal name; a collection must sit under the row that claims its prefix;
- settings: the top-level sections of `server/src/dmw/kernel/configuration_defaults.toml`.

Each is claimed by exactly one row. A row has one owner, or none and a `gap`; every other place
doing the same job is `to_merge` with its finding id, every repository path a row names must
exist, and a row holds only the known fields, each of its type. The ratchet baselines found in
the tree each have a ceiling in `[baselines]` that equals their entries: what each check allows,
so an entry counts its `count` where it has one, and a declaration counts every `baseline` list
it holds, however deep. `scripts/code_map.py` builds and renders this with the rest of the map;
its `--check` fails on any problem listed here. Standard library only.
"""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal, cast, get_args

from ratchet_baseline import ignore_section

INPUT_FILE: Final = Path("scripts/owner_map.toml")
CONFIGURATION_DEFAULTS: Final = Path("server/src/dmw/kernel/configuration_defaults.toml")
ROUTES_ROOT: Final = Path("server/src/dmw/api/routes")
SERVER_ROOT: Final = Path("server/src/dmw")
BASELINE_ROOTS: Final = ("scripts", "frontend/scripts", "server/src", "server/tests")
DECLARATIONS_WITH_BASELINES: Final = (
    "frontend/layers.json",
    "connector/layers.json",
    "frontend/shared-components.json",
)
# Ignore files with a baseline section (ratchet_baseline.ignore_section): the files a formatter
# leaves until they are split (check-line-length).
IGNORE_FILES_WITH_BASELINES: Final = ("frontend/.prettierignore",)
SKIPPED_FOLDERS: Final = frozenset({"node_modules", "dist", "build", "__pycache__"})
FINDING: Final = re.compile(r"^(?:SC|SRD|WEB|EDGES|ARCH)-\d+$|^P\d+$")
COLLECTION: Final = re.compile(
    r'^[A-Z_]*COLLECTION(?:_NAME)?(?::\s*Final(?:\[str\])?)?\s*=\s*"([a-z]+)_[a-z_]+"',
    re.MULTILINE,
)
COLLECTION_CALL: Final = re.compile(r'document_collection\(\s*"([a-z]+)_[a-z_]+"')
BASELINE_NAME: Final = re.compile(r"baseline\.(?:toml|json)$")
ROW_FIELDS: Final = {
    "id": str,
    "group": str,
    "concern": str,
    "owner": str,
    "outside": bool,
    "also": list,
    "kept_by": str,
    "to_merge": list,
    "debt": list,
    "gap": list,
    "target": str,
    "claims": dict,
}
MERGE_FIELDS: Final = {"path": str, "finding": str, "what": str, "outside": bool}

ClaimKind = Literal["folders", "routes", "stores", "settings"]
CLAIM_KINDS: Final = cast("tuple[ClaimKind, ...]", get_args(ClaimKind))
CLAIM_WORDS: Final = {
    "folders": "top-level folder",
    "routes": "route group",
    "stores": "store prefix",
    "settings": "settings section",
}


@dataclass(frozen=True, slots=True)
class Merge:
    """A second place doing a concern's job today, which goes into its owner."""

    path: str
    finding: str
    what: str
    outside: bool


@dataclass(frozen=True, slots=True)
class Concern:
    id: str
    group: str
    concern: str
    owner: str | None
    outside: bool
    also: tuple[str, ...]
    kept_by: str
    to_merge: tuple[Merge, ...]
    debt: tuple[str, ...]
    gap: tuple[str, ...]
    target: str
    claims: dict[ClaimKind, tuple[str, ...]]


@dataclass(frozen=True, slots=True)
class OwnerMap:
    concerns: tuple[Concern, ...]
    claimed: dict[ClaimKind, dict[str, str]]
    baselines: dict[str, int]
    problems: tuple[str, ...]


def _strings(value: object) -> tuple[str, ...]:
    return tuple(str(item) for item in value) if isinstance(value, list) else ()


def _shape_problems(table: dict[str, object], fields: dict[str, type], where: str) -> list[str]:
    """Unknown fields, fields of the wrong type, and lists that hold anything but text."""
    problems = [f"{where}: unknown field {key!r}" for key in table if key not in fields]
    for key, value in table.items():
        kind = fields.get(key)
        if kind is None:
            continue
        if not isinstance(value, kind):
            problems.append(f"{where}: {key!r} must be a {kind.__name__}")
        elif isinstance(value, str) and not value.strip():
            problems.append(f"{where}: {key!r} is empty")
        elif (
            isinstance(value, list)
            and key != "to_merge"
            and not all(isinstance(item, str) for item in value)
        ):
            problems.append(f"{where}: {key!r} lists text only")
    return problems


def _concern(row: dict[str, object]) -> tuple[Concern, list[str]]:
    where = f"{INPUT_FILE.as_posix()} {row.get('id') or '(no id)'}"
    problems = _shape_problems(row, ROW_FIELDS, where)
    claims = row.get("claims", {})
    claim_table = claims if isinstance(claims, dict) else {}
    problems += [
        f"{where}: unknown claim kind {kind!r}" for kind in claim_table if kind not in CLAIM_KINDS
    ]
    merges = row.get("to_merge", [])
    merge_rows = merges if isinstance(merges, list) else []
    for merge in merge_rows:
        if not isinstance(merge, dict):
            problems.append(f"{where}: each to_merge entry is a table")
            continue
        problems += _shape_problems(merge, MERGE_FIELDS, f"{where} to_merge")
        problems += [
            f"{where} to_merge: needs {key!r}"
            for key in ("path", "finding", "what")
            if key not in merge
        ]
    concern = Concern(
        id=str(row.get("id", "")),
        group=str(row.get("group", "")),
        concern=str(row.get("concern", "")),
        owner=str(row["owner"]) if "owner" in row else None,
        outside=row.get("outside") is True,
        also=_strings(row.get("also")),
        kept_by=str(row.get("kept_by", "")),
        to_merge=tuple(
            Merge(
                str(merge.get("path", "")),
                str(merge.get("finding", "")),
                str(merge.get("what", "")),
                merge.get("outside") is True,
            )
            for merge in merge_rows
            if isinstance(merge, dict)
        ),
        debt=_strings(row.get("debt")),
        gap=_strings(row.get("gap")),
        target=str(row.get("target", "")),
        claims={kind: _strings(claim_table.get(kind)) for kind in CLAIM_KINDS},
    )
    return concern, problems


def _python_files(root: Path) -> list[Path]:
    return sorted(
        path
        for path in root.rglob("*.py")
        if not any(part in SKIPPED_FOLDERS for part in path.relative_to(root).parts)
    )


def discovered(repository: Path) -> dict[ClaimKind, dict[str, tuple[str, ...]]]:
    """Each thing a row must claim, with the files it was found in (stores only)."""
    folders: dict[str, tuple[str, ...]] = {
        path.name: ()
        for path in repository.iterdir()
        if path.is_dir()
        and (path.name == ".github" or not path.name.startswith("."))
        and path.name not in SKIPPED_FOLDERS
    }
    routes_root = repository / ROUTES_ROOT
    routes: dict[str, tuple[str, ...]] = {
        path.name: ()
        for path in (routes_root.iterdir() if routes_root.is_dir() else ())
        if (path.is_dir() and path.name not in SKIPPED_FOLDERS)
        or (path.suffix == ".py" and path.name != "__init__.py")
    }
    stores: dict[str, tuple[str, ...]] = {}
    server_root = repository / SERVER_ROOT
    for path in _python_files(server_root) if server_root.is_dir() else []:
        text = path.read_text(encoding="utf-8")
        for prefix in [*COLLECTION.findall(text), *COLLECTION_CALL.findall(text)]:
            stores[prefix] = (*stores.get(prefix, ()), path.relative_to(repository).as_posix())
    defaults = repository / CONFIGURATION_DEFAULTS
    sections = tomllib.loads(defaults.read_text(encoding="utf-8")) if defaults.is_file() else {}
    settings: dict[str, tuple[str, ...]] = {
        name: () for name, value in sections.items() if isinstance(value, dict)
    }
    return {"folders": folders, "routes": routes, "stores": stores, "settings": settings}


def _entries(value: object) -> int:
    """Entries a check allows: each item counts its `count` where it has one, else one."""
    items = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
    return sum(
        item["count"] if isinstance(item, dict) and isinstance(item.get("count"), int) else 1
        for item in items
    )


def _declared_entries(value: object) -> int:
    """A declaration's allowances: every list under a `baseline` key, however deep."""
    if isinstance(value, dict):
        return sum(
            _entries(item) if key == "baseline" else _declared_entries(item)
            for key, item in value.items()
        )
    if isinstance(value, list):
        return sum(_declared_entries(item) for item in value)
    return 0


def baseline_entries(path: Path, table: str | None = None) -> int:
    """The entries a ratchet baseline holds. A TOML file counts the tables in its top-level
    arrays (only `table`, where the file also keeps records that may grow); a JSON baseline its
    keys or items; a declaration (`layers.json`, `shared-components.json`) its `baseline` lists;
    an ignore file the entries of its section `table`."""
    if path.as_posix().endswith(IGNORE_FILES_WITH_BASELINES):
        if not table:
            message = f"{path.name}: its ceiling in [baselines] must name its section (`table`)"
            raise ValueError(message)
        return len(ignore_section(path, table))
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".toml":
        data = tomllib.loads(text)
        if table:
            return _entries(data.get(table, []))
        return sum(_entries(item) for item in data.values() if isinstance(item, list))
    data = json.loads(text)
    if path.as_posix().endswith(DECLARATIONS_WITH_BASELINES):
        return _declared_entries(data)
    return _entries(data)


def baseline_files(repository: Path) -> list[str]:
    found = {
        path.relative_to(repository).as_posix()
        for root in BASELINE_ROOTS
        if (repository / root).is_dir()
        for path in (repository / root).rglob("*")
        if path.is_file()
        and BASELINE_NAME.search(path.name)
        and not any(part in SKIPPED_FOLDERS for part in path.parts)
    }
    found |= {
        name
        for name in (*DECLARATIONS_WITH_BASELINES, *IGNORE_FILES_WITH_BASELINES)
        if (repository / name).is_file()
    }
    return sorted(found)


def _row_problems(concern: Concern, repository: Path) -> list[str]:
    where = f"{INPUT_FILE.as_posix()} {concern.id or '(no id)'}"
    problems = []
    if not concern.id or not concern.group or not concern.concern:
        problems.append(f"{where}: a row needs id, group and concern")
    if (concern.owner is None) == (not concern.gap):
        problems.append(f"{where}: name one owner, or none and a gap with its finding ids")
    if concern.gap and not concern.target:
        problems.append(f"{where}: a gap names its target")
    findings = [*concern.debt, *concern.gap, *(merge.finding for merge in concern.to_merge)]
    problems += [
        f"{where}: {finding!r} is not a finding id"
        for finding in findings
        if not FINDING.match(finding)
    ]
    paths = [] if concern.owner is None or concern.outside else [concern.owner]
    paths += [*concern.also, *(merge.path for merge in concern.to_merge if not merge.outside)]
    problems += [
        f"{where}: {path} does not exist" for path in paths if not (repository / path).exists()
    ]
    problems += [
        f"{where}: {merge.path} is both an owner's place and a place to merge"
        for merge in concern.to_merge
        if merge.path in {concern.owner, *concern.also}
    ]
    return problems


def _claim_problems(
    concerns: tuple[Concern, ...], found: dict[ClaimKind, dict[str, tuple[str, ...]]]
) -> tuple[dict[ClaimKind, dict[str, str]], list[str]]:
    claimed: dict[ClaimKind, dict[str, str]] = {kind: {} for kind in CLAIM_KINDS}
    problems = []
    for kind in CLAIM_KINDS:
        word = CLAIM_WORDS[kind]
        for concern in concerns:
            for item in concern.claims[kind]:
                if item in claimed[kind]:
                    problems.append(
                        f"{word} {item!r} is claimed by two rows:"
                        f" {claimed[kind][item]} and {concern.id}"
                    )
                elif item not in found[kind]:
                    problems.append(f"{concern.id}: claims {word} {item!r}, which does not exist")
                claimed[kind].setdefault(item, concern.id)
        problems += [
            f"{word} {item!r} has no row in {INPUT_FILE.as_posix()} (claim it in `claims`)"
            for item in sorted(found[kind])
            if item not in claimed[kind]
        ]
    by_id = {concern.id: concern for concern in concerns}
    for prefix, files in sorted(found["stores"].items()):
        row = by_id.get(claimed["stores"].get(prefix, ""))
        homes = (row.owner or "", *row.also) if row else ()
        problems += [
            f"{file}: a {prefix}_ collection outside its owner {row.id}"
            for file in files
            if row and not any(home and file.startswith(f"{home}/") for home in homes)
        ]
    return claimed, problems


def build(repository: Path) -> OwnerMap:
    inputs = tomllib.loads((repository / INPUT_FILE).read_text(encoding="utf-8"))
    rows = inputs.get("concerns", [])
    parsed = [_concern(row) for row in rows if isinstance(row, dict)]
    concerns = tuple(concern for concern, _ in parsed)
    problems = [problem for _, shape in parsed for problem in shape]
    problems += [problem for concern in concerns for problem in _row_problems(concern, repository)]
    ids = [concern.id for concern in concerns]
    problems += [
        f"{INPUT_FILE.as_posix()}: id {i!r} is used twice"
        for i in sorted(set(ids))
        if ids.count(i) > 1
    ]
    claimed, claim_problems = _claim_problems(concerns, discovered(repository))
    problems += claim_problems
    ceilings: dict[str, int] = {}
    tables: dict[str, str] = {}
    for path, ceiling in inputs.get("baselines", {}).items():
        if isinstance(ceiling, dict):
            ceilings[path], tables[path] = int(ceiling["entries"]), str(ceiling["table"])
        else:
            ceilings[path] = int(ceiling)
    counts = {
        path: baseline_entries(repository / path, tables.get(path))
        for path in baseline_files(repository)
    }
    for path, count in counts.items():
        if path not in ceilings:
            problems.append(f"baseline {path} has no ceiling in [baselines] (it holds {count})")
        elif count > ceilings[path]:
            problems.append(f"baseline {path} grew: {count} entries, ceiling {ceilings[path]}")
        elif count < ceilings[path]:
            problems.append(f"baseline {path} shrank to {count}: lower its ceiling to {count}")
    problems += [f"[baselines] {path}: no such baseline" for path in ceilings if path not in counts]
    return OwnerMap(concerns, claimed, counts, tuple(problems))


def _code(paths: tuple[str, ...]) -> str:
    return ", ".join(f"`{path}`" for path in paths)


def _owner_cell(concern: Concern) -> str:
    if concern.owner is None:
        return f"**none: gap** ({', '.join(concern.gap)}). Target: {concern.target}."
    owner = concern.owner if concern.outside else f"`{concern.owner}`"
    return f"{owner}; also {_code(concern.also)}" if concern.also else owner


def _open_cell(concern: Concern) -> str:
    merges = [f"`{merge.path}` ({merge.finding}): {merge.what}" for merge in concern.to_merge]
    if merges and concern.owner is not None:
        merges[0] = f"to merge: {merges[0]}"
    elif merges:
        merges[0] = f"today: {merges[0]}"
    if concern.debt:
        merges.append(f"open at the owner: {', '.join(concern.debt)}")
    return "; ".join(merges) or "—"


def render(owner_map: OwnerMap) -> list[str]:
    concerns = owner_map.concerns
    gaps = sum(concern.owner is None for concern in concerns)
    merging = sum(concern.owner is not None and bool(concern.to_merge) for concern in concerns)
    lines = [
        "",
        "## Who owns what",
        "",
        f"Generated from `{INPUT_FILE.as_posix()}` ({Path(__file__).name}); change a row there.",
        "Find what you want to do or change, then build at its owner. *To merge* names a second",
        "place doing the same job today: never extend it, fold it into the owner (its finding id",
        "says why). *Open at the owner* is debt the owner itself carries. A gap has no owner yet:",
        "raise it before you build one. Finding ids are the ownership audits of 19 Dec 2026.",
        "",
        f"{len(concerns)} concerns: {len(concerns) - gaps - merging} with one owner,"
        f" {merging} with one owner and places to merge into it, {gaps} with none (gaps).",
    ]
    groups = list(dict.fromkeys(concern.group for concern in concerns))
    for group in groups:
        lines += [
            "",
            f"### {group}",
            "",
            "| Concern | Owner | Kept by | To merge or open |",
            "|---|---|---|---|",
        ]
        lines += [
            f"| {concern.concern} | {_owner_cell(concern)} | {concern.kept_by or '—'}"
            f" | {_open_cell(concern)} |"
            for concern in concerns
            if concern.group == group
        ]
    lines += [
        "",
        "### What each row claims",
        "",
        "Every one of these is found in the tree and claimed by exactly one row.",
        "",
        "| Kind | Claimed by |",
        "|---|---|",
    ]
    for kind in CLAIM_KINDS:
        by_row: dict[str, list[str]] = {}
        for item, row in sorted(owner_map.claimed[kind].items()):
            by_row.setdefault(row, []).append(f"`{item}`")
        cells = "; ".join(f"{row}: {', '.join(items)}" for row, items in by_row.items())
        lines.append(f"| {CLAIM_WORDS[kind]}s | {cells} |")
    lines += [
        "",
        "### Ratchet baselines",
        "",
        "Each holds exactly its ceiling in `[baselines]`: growth needs that line raised in"
        " review; a change that shrinks one lowers it.",
        "",
        "| Baseline | Entries |",
        "|---|---|",
    ]
    lines += [f"| `{path}` | {count} |" for path, count in owner_map.baselines.items()]
    return lines
