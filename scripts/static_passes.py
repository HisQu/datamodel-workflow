"""The static check leaves that passed for one exact tree: HEAD and the working tree's hash, as
scripts/tree_guard.py computes them. `just check-leaves` and `just verify` skip a leaf that passed
for the tree they run on (Johannes, 28 Oct: the same checks ran three times on one tree in batch
15, gate-time audit P2). A changed tree, a failed leaf or a missing record runs the leaf again.

One record per checkout, `.local/check-runs/static-passes.json`, for one tree at a time: a pass
for another tree replaces it. What Git ignores (installed packages, caches) is outside the hash,
as it is outside the tree guard. The gate never reads it: it runs every check on its snapshot.
Standard library only."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from tree_guard import TreeState

RECORD: Final = Path(".local") / "check-runs" / "static-passes.json"


def passes(directory: Path, state: TreeState) -> dict[str, str]:
    """Each leaf that passed for exactly this tree, with when; empty for any other tree."""
    try:
        record = json.loads((directory / RECORD).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}
    if record.get("head") != state.head or record.get("tree") != state.tree:
        return {}
    passed = record.get("passed", {})
    return {str(leaf): str(at) for leaf, at in passed.items()} if isinstance(passed, dict) else {}


def record_passes(directory: Path, state: TreeState, leaves: list[str]) -> None:
    """Adds `leaves` as passed now for this tree; a record for another tree is replaced."""
    if not leaves:
        return
    now = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    passed = {**passes(directory, state), **dict.fromkeys(leaves, now)}
    record = {"head": state.head, "tree": state.tree, "passed": passed}
    path = directory / RECORD
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(f".{os.getpid()}.tmp")
    partial.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")  # noqa: TID251 - standard library only, as gate_runner
    partial.replace(path)
