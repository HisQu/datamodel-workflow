"""`just wt retire` (scripts/worktrees.py, WT-L): what a retire refuses and lets pass that it
didn't before. An install another worktree borrows from the tree refuses it, a commit the owner file
records as a proof passes the reflog guard, and Lords Command's copies still refuse, with the
command that removes them named. Every other guard: test_worktrees.py."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

import pytest

from tests.setup.worktree_support import commit, git, link, made

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType


# Spec: WT-L, from the orchestrator's note of 31 Oct 2026: PK-4+5's `frontend/node_modules` is a
# junction into permissions-page's tree, so retiring permissions-page would pull an install from
# under it. An install in another worktree that is a link into the tree refuses its retire, by
# name: each place the gate keeps installs in, a package or scoped package `npm link` put in one,
# or a link there to the folder that holds the tree (Sol r2).
@pytest.mark.parametrize(
    ("borrowed", "into"),
    [
        ("frontend/node_modules", "node_modules"),
        ("frontend/node_modules/dependency", "node_modules"),
        ("frontend/node_modules/@scope/dependency", "node_modules"),
        ("connector/packaging/tray/node_modules", "node_modules"),
        ("tools/reader/.venv", "node_modules"),
        ("frontend/node_modules/trees", ".."),
    ],
)
def test_retire_refuses_while_another_worktree_links_into_it(
    worktrees: ModuleType, shared: Path, borrowed: str, into: str
) -> None:
    tree = made(worktrees, shared)
    (tree / "node_modules").mkdir()
    borrower = made(worktrees, shared, "borrower")
    (borrower / borrowed).parent.mkdir(parents=True)
    link((tree / into).resolve(), borrower / borrowed)

    with pytest.raises(worktrees.Refused, match="links in other worktrees lead into it") as refused:
        worktrees.retire(shared, "pkg", act=True)
    assert str(borrower / borrowed) in str(refused.value)
    assert (tree / "node_modules").is_dir()


# Spec: the orchestrator's ruling (29 Dec 2026): the search looks where installs are and nowhere
# else. A link anywhere else dangles once the tree moves, which costs a link, never work.
def test_a_link_outside_the_places_of_installs_does_not_keep_the_tree(
    worktrees: ModuleType, shared: Path
) -> None:
    tree = made(worktrees, shared)
    borrower = made(worktrees, shared, "borrower")
    (borrower / "tools" / "a" / "b").mkdir(parents=True)
    link(tree, borrower / "tools" / "a" / "b" / "dependency")

    worktrees.retire(shared, "pkg", act=True)

    assert (shared.parent / ".local" / "wt-retired" / "pkg" / "notes.txt").is_file()
    assert os.path.lexists(borrower / "tools" / "a" / "b" / "dependency")


def red_check(tree: Path) -> str:
    """A commit made on purpose and reset away, as a red check is: only reflogs keep it."""
    commit(tree, "red.txt", "a red check\n")
    proof = git(tree, "rev-parse", "HEAD").strip()
    git(tree, "reset", "--quiet", "--hard", "origin/v2")
    return proof


# Spec: WT-L (the orchestrator's 10:12 note): the owner file lists proof commits, and the reflog
# guard lets exactly those pass, each with its full commit and a reason. An unrecorded one, a
# short hash or a proof without a reason still refuses.
@pytest.mark.parametrize(
    ("which", "reason", "refusal"),
    [
        ("the proof", "a red check for QL-3", None),
        ("another commit", "a red check", "reflogs keep commits"),
        ("a short hash", "a red check", "full commit and a reason"),
        ("the proof", " ", "full commit and a reason"),
    ],
)
def test_a_proof_passes_the_reflog_guard_only_as_its_owner_file_records_it(
    worktrees: ModuleType, shared: Path, which: str, reason: str, refusal: str | None
) -> None:
    tree = made(worktrees, shared)
    proof = red_check(tree)
    commit_id = {"the proof": proof, "another commit": "0" * 40, "a short hash": proof[:12]}[which]
    owner_file = tree.parent / "pkg.owner.toml"
    proofs = f'\n[[proofs]]\ncommit = "{commit_id}"\nreason = "{reason}"\n'
    owner_file.write_text(owner_file.read_text(encoding="utf-8") + proofs, encoding="utf-8")

    if refusal is None:
        worktrees.retire(shared, "pkg", act=True)
        assert (shared.parent / ".local" / "wt-retired" / "pkg").is_dir()
    else:
        with pytest.raises(worktrees.Refused, match=refusal):
            worktrees.retire(shared, "pkg", act=True)
        assert tree.is_dir()
