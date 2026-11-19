"""`just wt retire` (scripts/worktrees.py, WT-L): what a retire refuses and lets pass that it
didn't before. A link from another worktree into the tree refuses it, a commit the owner file
records as a proof passes the reflog guard, and Lords Command's copies still refuse, with the
command that removes them named. Every other guard: test_worktrees.py."""

from __future__ import annotations

import importlib
import os
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.setup.worktree_support import commit, git, link, made

if TYPE_CHECKING:
    from types import ModuleType


# Spec: the orchestrator's (a) on WT-L, 31 Oct 2026, after two Sol rounds: only Lords knows which
# copies are its own, so a retire never moves them. Lords' role files, a stack skill's copy and
# its instructions file still refuse the retire, and the refusal names Lords' own command.
def test_lords_copies_still_refuse_and_the_refusal_names_lords_uninstall(
    worktrees: ModuleType, shared: Path
) -> None:
    tree = made(worktrees, shared)
    common = Path(git(shared, "rev-parse", "--path-format=absolute", "--git-common-dir").strip())
    (common / "info").mkdir(exist_ok=True)
    (common / "info" / "exclude").write_text("/CLAUDE.local.md\n", encoding="utf-8")
    for folder, name in ((".lords", "role-coder.md"), (".claude/skills/spec-tests", "SKILL.md")):
        (tree / folder).mkdir(parents=True)
        (tree / folder / ".gitignore").write_bytes(b"*\n")
        (tree / folder / name).write_text("fictional\n", encoding="utf-8")
    (tree / "CLAUDE.local.md").write_text("<!-- lords-command:begin -->\n", encoding="utf-8")

    with pytest.raises(worktrees.Refused, match="ignored files outside build folders") as refused:
        worktrees.retire(shared, "pkg", act=True)
    assert "lords uninstall --place" in str(refused.value)
    assert (tree / ".lords" / "role-coder.md").is_file()
    assert (tree / "CLAUDE.local.md").is_file()


# Spec: WT-L, from the orchestrator's note of 31 Oct 2026: PK-4+5's `frontend/node_modules` is a
# junction into permissions-page's tree, so retiring permissions-page would pull an install from
# under it. A link in another worktree that leads into the tree refuses its retire, by name:
# the install itself, a package `npm link` put in one, a link deep in its folders (Sol r1), or a
# link to the folder that holds the tree (Sol r2).
@pytest.mark.parametrize(
    ("borrowed", "into"),
    [
        ("frontend/node_modules", "node_modules"),
        ("frontend/node_modules/dependency", "node_modules"),
        ("tools/a/b/c/dependency", "node_modules"),
        ("tools/trees", ".."),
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


# Spec: Sol r2 on WT-L: the search for links reads every other worktree, so a tree that a cheaper
# guard refuses never pays for it; `retire_expired` tries one expired package after another.
def test_a_tree_another_guard_refuses_never_searches_the_other_worktrees(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = made(worktrees, shared)
    (tree / "draft.txt").write_text("untracked\n", encoding="utf-8")
    searched: list[Path] = []

    def search(_registered: object, retiring: Path) -> list[str]:
        searched.append(retiring)
        return []

    monkeypatch.setattr(worktrees_guards(), "links_into", search)

    with pytest.raises(worktrees.Refused, match="changes or untracked files"):
        worktrees.retire(shared, "pkg", act=True)
    assert searched == []


# Spec: the orchestrator's brief (19 Nov 2026): the search for links reads each folder of the other
# worktrees once and asks nothing more per entry than its listing gave. With one lstat per entry,
# one search over 325 worktrees took 592 s on this PC, and a retire runs it twice.
def test_the_search_for_links_asks_nothing_per_entry_beyond_the_listing(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = made(worktrees, shared)
    borrower = made(worktrees, shared, "borrower")
    for number in range(20):
        (borrower / f"entry-{number}.txt").write_text("fictional\n", encoding="utf-8")
    asked: list[str] = []
    # Path.stat and Path.lstat end here, as would a per-entry os.lstat; what os.scandir read
    # doesn't (on POSIX DirEntry.stat asks the system itself, which this can't see).
    for name in ("lstat", "stat"):
        real = getattr(os, name)

        def counted(
            path: object, *arguments: object, _real: object = real, **options: object
        ) -> object:
            asked.append(Path(os.fspath(path)).name)  # type: ignore[call-overload]
            return _real(path, *arguments, **options)  # type: ignore[operator]

        monkeypatch.setattr(os, name, counted)
    guards = worktrees_guards()

    assert guards.links_into(guards.worktrees(shared), tree) == []
    assert [name for name in asked if name.startswith("entry-")] == []


def worktrees_guards() -> ModuleType:
    """scripts/worktree_guards.py, which retire's guards live in."""
    return importlib.import_module("worktree_guards")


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
