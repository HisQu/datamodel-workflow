"""The static check leaves that passed for one exact tree: HEAD and the working tree's hash, as
scripts/tree_guard.py computes them, run in the same check context. `just check-leaves` and
`just verify` skip a leaf that passed for the tree they run on (Johannes, 28 Oct: the same checks
ran three times on one tree in batch 15, gate-time audit P2). A changed tree or context, a failed
leaf or a missing record runs the leaf again.

One record per checkout, `.local/check-runs/static-passes.json`, for one tree at a time: a pass
for another tree replaces it; a leaf that fails loses its pass. Updates hold an OS file lock, so
two runs in one checkout don't drop each other's results. What Git ignores (installed packages,
caches) is outside the hash, as it is outside the tree guard. The gate never reads the record: it
runs every check on its snapshot. Standard library only."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Final

from gate_runner.snapshot import try_lock

if TYPE_CHECKING:
    from collections.abc import Iterator

    from tree_guard import TreeState

RECORD: Final = Path(".local") / "check-runs" / "static-passes.json"
LOCK_TIMEOUT_SECONDS: Final = 60
CONTEXT_PREFIXES: Final = (
    "PYTEST",
    "VITEST",
    "NODE_",
    "NPM_CONFIG_",
    "UV_",
    "RUFF",
    "MYPY",
    "PYTHON",
    "DMW_",
    "FILE_",
    "PLAYWRIGHT",
    "COMPANION_",
)
"""Environment variables the checks or their tools read, which can change what a check runs
(`PYTEST_ADDOPTS=--collect-only`, `DMW_TEST_NUMERIC=1`, `FILE_FAIL_LINES`): a pass counts only in
the same values. `DMW_` covers DMW's own; the rest are what the checks read today."""


def check_context() -> str:
    """A digest of the environment variables that steer the checks' tools."""
    steering = sorted(
        (name, value)
        for name, value in os.environ.items()
        if name.upper().startswith(CONTEXT_PREFIXES)
    )
    return hashlib.sha256(json.dumps(steering).encode()).hexdigest()  # noqa: TID251 - standard library only


def _read(directory: Path) -> dict[str, object]:
    try:
        record = json.loads((directory / RECORD).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}
    return record if isinstance(record, dict) else {}


def passes(directory: Path, state: TreeState) -> dict[str, str]:
    """Each leaf that passed for exactly this tree and context, with when; else empty."""
    record = _read(directory)
    key = {"head": state.head, "tree": state.tree, "context": check_context()}
    if any(record.get(name) != value for name, value in key.items()):
        return {}
    passed = record.get("passed", {})
    return {str(leaf): str(at) for leaf, at in passed.items()} if isinstance(passed, dict) else {}


@contextlib.contextmanager
def _locked(directory: Path) -> Iterator[None]:
    lock_path = (directory / RECORD).with_suffix(".lock")
    deadline = time.monotonic() + LOCK_TIMEOUT_SECONDS
    while (handle := try_lock(lock_path)) is None:
        if time.monotonic() > deadline:
            message = f"{lock_path} stayed locked for {LOCK_TIMEOUT_SECONDS} s; nothing recorded."
            raise TimeoutError(message)
        time.sleep(0.2)
    with handle:
        yield


def record_outcomes(
    directory: Path, state: TreeState, passed: list[str], failed: list[str]
) -> None:
    """Adds `passed` as passed now and drops `failed`, for this tree and context; a record for
    another tree or context is replaced."""
    if not passed and not failed:
        return
    now = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    path = directory / RECORD
    with _locked(directory):
        kept = {leaf: at for leaf, at in passes(directory, state).items() if leaf not in failed}
        record = {
            "head": state.head,
            "tree": state.tree,
            "context": check_context(),
            "passed": {**kept, **dict.fromkeys(passed, now)},
        }
        partial = path.with_suffix(f".{os.getpid()}.tmp")
        partial.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")  # noqa: TID251 - standard library only, as gate_runner
        partial.replace(path)
