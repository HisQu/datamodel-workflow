"""The merge rules' new defaults on a deploy (ADR-0028 amendment of 14 Dec, D-12).

On the old stack Ada makes one more project and sets its `executable` row by hand. On the
commit's stack the start-up step `permission_defaults_2026_12_14` has moved the `data_model`,
`executable` and `governance` rows to `allowed` wherever nobody set them by hand: the server
logged, per row, how many projects it moved and how many kept a value set by hand; the staged
project keeps its chosen row and every other project reads `allowed`; and the rules records it
wrote are its only new permission records, one per moved project and one for the installation's
defaults. A second start of the same stack moves nothing and writes no record. Project IDs and
counts only. Bare Python, as deploy_rehearse.
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Final

import deploy_rehearsal_library as library
import deploy_rehearsal_world as world
from sandbox_runner import SandboxError, accounts

if TYPE_CHECKING:
    from pathlib import Path

RULES_FILE: Final = "rules.json"
MOVE: Final = "permission_defaults_2026_12_14"
ROWS: Final = ("data_model", "executable", "governance")
ALLOWED: Final = {"contributor": "allowed", "project_administrator": "allowed"}
CHOSEN: Final = {"contributor": "never", "project_administrator": "never"}
"""The row Ada sets by hand on the old stack: a project that wants every tool reviewed."""
PERMISSION_RECORDS: Final = world.StoredKind(
    "permission records", "accounts_permission_events", "no_such_field", 0
)
"""Every permission record, counted as one group (no record has the field)."""
_LOGGED: Final = re.compile(
    rf"{MOVE}: row (\w+) moved in (\d+) projects, kept by hand in (\d+)"
)


def stage(origin: str, seed_files: Path) -> None:
    """Ada's project with its `executable` row chosen by hand, in rules.json."""
    session = library.ada_session(origin, seed_files)
    created = session.call(
        "POST",
        "/projects",
        {"name": "Fictional chosen rules", "start_with_dmw_library": False},
    )
    project = accounts.text_at(created, "id")
    path = f"/projects/{project}/settings"
    rules = _rules(session.call("GET", path))
    started_with = _object(rules.get("merge_rules"))
    merge_rules = {**started_with, "executable": CHOSEN}
    session.call(
        "PUT",
        path,
        {
            "rules": {**rules, "merge_rules": merge_rules},
            "reason": "Fictional: tools get a look.",
        },
    )
    # An old stack whose new project already starts at the new defaults made the move itself.
    staged_world = {
        "chosen": project,
        "moved_before": all(started_with.get(row) == ALLOWED for row in ROWS),
    }
    (seed_files / RULES_FILE).write_text(json.dumps(staged_world), encoding="utf-8")


def staged(seed_files: Path) -> bool:
    return (seed_files / RULES_FILE).is_file()


def records(compose: list[str]) -> int:
    """How many permission records the stack holds."""
    return sum(world.stored_shapes(compose, PERMISSION_RECORDS).values())


def applied(
    compose: list[str], origin: str, seed_files: Path, records_before: int
) -> list[str]:
    """On the commit's stack: the move's logged counts, each project's rows, and its records,
    as check lines; SandboxError where one is wrong. Where the old stack had made the move
    itself, the commit's stack moves no row and writes no record (the move runs once)."""
    staged_world = json.loads((seed_files / RULES_FILE).read_text(encoding="utf-8"))
    chosen = staged_world["chosen"]
    if staged_world.get("moved_before"):
        return _nothing_to_move(compose, origin, seed_files, records_before, chosen)
    logged = {
        match[1]: (int(match[2]), int(match[3]))
        for match in world.logged(compose, _LOGGED, f"`{MOVE}: row ... moved`")
    }
    if sorted(logged) != sorted(ROWS):
        message = f"{MOVE} logged rows {sorted(logged)}, not {sorted(ROWS)}"
        raise SandboxError(message)
    moved, kept = _project_rows(library.ada_session(origin, seed_files), chosen)
    lines = [
        f"row {row}: moved in {logged[row][0]}, kept by hand in {logged[row][1]}"
        for row in ROWS
    ]
    lines.append(f"projects at the new defaults: {', '.join(moved)}")
    lines.append(f"project keeping its chosen executable row: {', '.join(kept)}")
    written = records(compose) - records_before
    lines.append(f"permission records written: {written}")
    expected = max(logged[row][0] for row in ROWS) + 1
    if logged["executable"][1] != 1 or kept != [chosen] or written != expected:
        message = f"{MOVE} moved or wrote what it should not: {lines}"
        raise SandboxError(message)
    return lines


def _nothing_to_move(
    compose: list[str], origin: str, seed_files: Path, records_before: int, chosen: str
) -> list[str]:
    """After a deploy from a stack that had made the move: no row logged, no record written,
    and every project reads what it read before."""
    moved, kept = _project_rows(library.ada_session(origin, seed_files), chosen)
    again = world.logged(compose, _LOGGED, "", wait=False)
    written = records(compose) - records_before
    lines = [
        f"the old stack had made the move: {len(again)} rows moved now",
        f"projects at the new defaults: {', '.join(moved)}",
        f"project keeping its chosen executable row: {', '.join(kept)}",
        f"permission records written: {written}",
    ]
    if again or written or kept != [chosen]:
        message = f"{MOVE} moved or wrote what it should not: {lines}"
        raise SandboxError(message)
    return lines


def started_again(
    compose: list[str], origin: str, seed_files: Path, records_before: int
) -> str:
    """After a second start of the commit's stack, once a person signed in: nothing logged,
    nothing written."""
    library.ada_session(origin, seed_files).call("GET", "/projects")
    again = world.logged(compose, _LOGGED, "", wait=False)
    written = records(compose) - records_before
    if again or written:
        message = f"a second start moved {len(again)} rows and wrote {written} permission records"
        raise SandboxError(message)
    return "a second start moved no row and wrote no permission record"


def _project_rows(session: library.Session, chosen: str) -> tuple[list[str], list[str]]:
    """The projects whose three rows read `allowed`, and those keeping the chosen row."""
    moved: list[str] = []
    kept: list[str] = []
    for project in _listed(session.call("GET", "/projects")):
        project_id = accounts.text_at(project, "id")
        rules = _object(
            _rules(session.call("GET", f"/projects/{project_id}/settings")).get(
                "merge_rules"
            )
        )
        rows = {row: rules.get(row) for row in ROWS}
        if project_id == chosen and rows["executable"] == CHOSEN:
            kept.append(project_id)
        elif all(value == ALLOWED for value in rows.values()):
            moved.append(project_id)
        else:
            message = f"project {project_id} reads {rows} after the deploy"
            raise SandboxError(message)
    return sorted(moved), kept


def _rules(answer: object) -> dict[str, object]:
    return _object(answer.get("rules") if isinstance(answer, dict) else None)


def _object(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        message = (
            f"expected an object in the settings answer, got {type(value).__name__}"
        )
        raise SandboxError(message)
    return value


def _listed(answer: object) -> list[dict[str, object]]:
    return (
        [item for item in answer if isinstance(item, dict)]
        if isinstance(answer, list)
        else []
    )
