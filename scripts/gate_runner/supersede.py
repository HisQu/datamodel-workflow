# ruff: noqa: T201
"""A newer gate of a worktree supersedes that worktree's older gates (the gate-reattach brief (b),
7 Nov 2026): each gate job tracks the worktree's gate ref beside the commit it pins, the gate
moves the ref, and the fleet marks the older ones stale (`fleet list --mine`). Of those, this
cancels exactly the jobs whose own spec says they gate an older commit of this worktree, and
never a commit its owner file records as a proof. The fleet's stale mark selects; the job's spec
decides; its prose is never parsed (it also says "asks the same" of jobs that differ only in their
environment, where DMW's unit lives)."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from worktree_guards import Refused, recorded_proofs

from . import fleet
from .common import capture, tool

if TYPE_CHECKING:
    from pathlib import Path


def cancel_superseded(cli: str, checkout: Path, gated: str) -> list[str]:
    """Cancel this worktree's older stale gates, now that it gates `gated`; the ids cancelled.
    Only the newest gate does, the one the gate ref names: once another moved it past `gated`,
    before the pass or during it, this cancels nothing more (Sol r1 S2). Anything it can't read
    (the owner file's proofs, the fleet's lists) cancels nothing."""
    if gate_ref_now(checkout) != gated:
        print("A newer gate of this worktree moved its gate ref: it supersedes this one.")
        return []
    try:
        proofs = recorded_proofs(checkout.parent / f"{checkout.name}.owner.toml")
    except Refused as error:
        print(f"Older gates of this worktree stay: {error}.", flush=True)
        return []
    listed = fleet.call(cli, "list", "--mine", "--json")
    try:
        mine = json.loads(listed.stdout) if listed.returncode == 0 else None
    except ValueError:
        mine = None
    if not isinstance(mine, list):
        print("Older gates of this worktree stay: `fleet list --mine` gave no list.", flush=True)
        return []
    cancelled: list[str] = []
    for entry in mine:
        if not isinstance(entry, dict) or not entry.get("stale"):
            continue
        job_id = str(entry.get("id", ""))
        source = checkout_source(cli, job_id)
        if source is None or not superseded(source, checkout, gated, proofs):
            continue
        if gate_ref_now(checkout) != gated:
            print("A newer gate of this worktree moved its gate ref: it supersedes this one.")
            break
        answer = fleet.call(cli, "cancel", job_id)
        if answer.returncode != 0:
            detail = answer.stderr.strip() or f"exit {answer.returncode}"
            print(f"  `fleet cancel {job_id}` failed ({detail}): it may still run.", flush=True)
            continue
        cancelled.append(job_id)
        print(f"Superseded by this gate, cancelled: {job_id} (it gates {source['rev'][:9]}).")
    return cancelled


def checkout_source(cli: str, job_id: str) -> dict[str, str] | None:
    """The job's first input's source as the fleet holds it (`fleet show`), or None."""
    shown = fleet.call(cli, "show", job_id, "--json")
    if shown.returncode != 0:
        return None
    try:
        source = json.loads(shown.stdout)["spec"]["inputs"][0]["source"]
    except (ValueError, KeyError, IndexError, TypeError):
        return None
    if not isinstance(source, dict):
        return None
    return {str(key): str(value) for key, value in source.items()}


def superseded(source: dict[str, str], checkout: Path, gated: str, proofs: frozenset[str]) -> bool:
    """Whether a stale job's checkout `source` is an older gate of this worktree: it tracks the
    gate ref in this checkout and pins another commit than `gated`, neither a recorded proof nor
    a merge of one onto origin/v2 (its first parent)."""
    revision = source.get("rev", "")
    return (
        same_path(source.get("git", ""), checkout)
        and source.get("tracks") == fleet.GATE_REF
        and revision != gated
        and revision not in proofs
        and first_parent(checkout, revision) not in proofs
    )


def same_path(git: str, checkout: Path) -> bool:
    return git.replace("\\", "/").rstrip("/") == checkout.as_posix().rstrip("/")


def gate_ref_now(checkout: Path) -> str | None:
    """The commit this worktree's gate ref names now, or None."""
    argv = [tool("git"), "rev-parse", "--verify", "--quiet", f"{fleet.GATE_REF}^{{commit}}"]
    answer = capture(argv, cwd=checkout)
    return answer.stdout.strip() or None if answer.returncode == 0 else None


def first_parent(checkout: Path, commit: str) -> str | None:
    answer = capture([tool("git"), "rev-parse", "--verify", "--quiet", f"{commit}^1"], cwd=checkout)
    return answer.stdout.strip() or None if answer.returncode == 0 else None
