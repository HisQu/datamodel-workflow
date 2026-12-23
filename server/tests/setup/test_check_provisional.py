"""`just check-provisional` (scripts/check_provisional.py): a decision built before its acceptance
has one row in docs/provisional-register.toml, and code cites it by the row's ID only (SC-3,
SRD-12, WEB-12; the orchestrator's brief of 20 Dec 2026). Fictional trees only."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType

CHECK: Final[ModuleType] = importlib.import_module("check_provisional")

OPEN_ROW: Final = """
[[open]]
id = "PRV-001"
date = 2026-12-01
owner = "orchestrator"
decision = "Settling a Run means not now."
source = "the orchestrator, 1 Dec"
exit = "The orchestrator confirms it, or changes it"
"""
CLOSED_ROW: Final = """
[[closed]]
id = "PRV-002"
closed = 2026-10-27
by = "ADR-0032 accepted"
"""


def _tree(root: Path, register: str, files: dict[str, str]) -> None:
    """The register and these files, tracked as a gate snapshot lists them."""
    tracked = {CHECK.REGISTER: register, **files}
    for relative, text in tracked.items():
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / relative).write_text(text, encoding="utf-8")
    (root / ".gate-tracked-files").write_text("\0".join(tracked), encoding="utf-8")


def test_a_decision_cited_by_its_open_rows_id_passes(tmp_path: Path) -> None:
    # Spec: the marker in code is only the ID; one decision may have many markers.
    _tree(
        tmp_path,
        OPEN_ROW,
        {
            "server/src/inbox.py": '"""Settled Runs leave the count (PRV-001)."""\n',
            "frontend/src/inbox.ts": "// Settled Runs leave the badge too (PRV-001).\n",
        },
    )
    assert CHECK.findings(tmp_path) == []
    assert CHECK.main(["--root", str(tmp_path)]) == 0


def test_a_decision_marked_in_words_fails_wherever_code_says_it(tmp_path: Path) -> None:
    # Spec: the word itself is refused in code, so no decision is marked without a row.
    _tree(
        tmp_path,
        OPEN_ROW,
        {
            "server/src/inbox.py": '"""Settled Runs leave the count (PRV-001)."""\n',
            "server/src/keys.py": "# Built provisionally, awaiting acceptance.\n",
            "frontend/src/badge.tsx": "/** Ends the Run (15 Dec, Provisional). */\n",
            "connector/src/limits.ts": "// A provisionally-chosen bound.\n",
        },
    )
    found = CHECK.findings(tmp_path)
    assert sorted(line.split(":", 2)[:2] for line in found) == [
        ["connector/src/limits.ts", "1"],
        ["frontend/src/badge.tsx", "1"],
        ["server/src/keys.py", "1"],
    ]
    assert CHECK.main(["--root", str(tmp_path)]) == 1


def test_an_id_the_register_does_not_hold_open_fails(tmp_path: Path) -> None:
    # Spec: a cited ID must be open; a closed one means its markers go.
    _tree(
        tmp_path,
        OPEN_ROW + CLOSED_ROW,
        {
            "server/src/inbox.py": "# Settled Runs leave the count (PRV-001).\n",
            "server/src/types.py": "# Typed inputs (ADR-0032 D2, PRV-002).\n",
            "server/src/other.py": "# Something else (PRV-009).\n",
        },
    )
    found = CHECK.findings(tmp_path)
    assert len(found) == 2
    assert any(line.startswith("server/src/types.py:1: PRV-002 was closed") for line in found)
    assert any(line.startswith("server/src/other.py:1: PRV-009 is not in") for line in found)


def test_an_open_row_nothing_cites_fails(tmp_path: Path) -> None:
    # Spec: the check fails both ways: a register row with no marker is closed or cited.
    _tree(tmp_path, OPEN_ROW, {"server/src/inbox.py": "# Nothing cited here.\n"})
    assert CHECK.findings(tmp_path) == [
        f"{CHECK.REGISTER}: PRV-001 is open but no code cites it; close it or cite it"
    ]


def test_a_row_needs_every_field_a_known_owner_and_an_id_used_once(tmp_path: Path) -> None:
    # Spec: each row has a stable ID, a date, an owner (Johannes or the orchestrator) and its exit.
    broken = OPEN_ROW.replace('owner = "orchestrator"', 'owner = "a coder"').replace(
        'exit = "The orchestrator confirms it, or changes it"', 'exit = ""'
    ) + CLOSED_ROW.replace("PRV-002", "PRV-001")
    _tree(tmp_path, broken, {"server/src/inbox.py": "# (PRV-001)\n"})
    found = CHECK.findings(tmp_path)
    assert any("open PRV-001 lacks exit" in line for line in found)
    assert any("PRV-001: the owner is Johannes or orchestrator" in line for line in found)
    assert any("PRV-001 is used 2 times" in line for line in found)


def test_documents_stored_content_and_names_holding_the_word_are_not_markers(
    tmp_path: Path,
) -> None:
    # Spec: the brief's scope: the docs and the versioned seed content are left as they are,
    # and a name such as this check's recipe is no marker.
    _tree(
        tmp_path,
        OPEN_ROW,
        {
            "server/src/inbox.py": "# (PRV-001)\n",
            "docs/components/threads.md": "Built provisionally, awaiting acceptance.\n",
            "server/seed/library/README.md": "Built provisionally, awaiting acceptance.\n",
            "justfile": "check-provisional:\n    python scripts/check_provisional.py\n",
        },
    )
    assert CHECK.findings(tmp_path) == []
