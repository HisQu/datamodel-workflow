"""`just wt retire` (scripts/worktrees.py, WT-L): what a retire lets pass, each named, and what
it still refuses. Lords Command's own copies are set aside in the package's scratch, a commit the
owner file records as a proof passes the reflog guard, and a link from another worktree into the
tree refuses it. Every other guard: test_worktrees.py."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.setup.worktree_support import commit, git, link, made

if TYPE_CHECKING:
    from collections.abc import Callable
    from types import ModuleType

LORDS_BLOCK = "<!-- lords-command:begin -->\n@AGENTS.md\n<!-- lords-command:end -->\n"


def lords_copies(tree: Path, shared: Path) -> list[str]:
    """What Lords Command renders into a checkout: its role files and a stack skill's copy, each
    folder hidden by its own `.gitignore` of `*`, and its instructions file, which the
    repository's `info/exclude` hides (lords-core sync.rs)."""
    common = Path(git(shared, "rev-parse", "--path-format=absolute", "--git-common-dir").strip())
    (common / "info").mkdir(exist_ok=True)
    with (common / "info" / "exclude").open("a", encoding="utf-8") as exclude:
        exclude.write("/CLAUDE.local.md\n/AGENTS.override.md\n")
    for folder, name in ((".lords", "role-coder.md"), (".claude/skills/spec-tests", "SKILL.md")):
        (tree / folder).mkdir(parents=True)
        (tree / folder / ".gitignore").write_bytes(b"*\n")
        (tree / folder / name).write_text("fictional\n", encoding="utf-8")
    (tree / "CLAUDE.local.md").write_text(LORDS_BLOCK, encoding="utf-8")
    return [
        ".claude/skills/spec-tests/.gitignore",
        ".claude/skills/spec-tests/SKILL.md",
        ".lords/.gitignore",
        ".lords/role-coder.md",
        "CLAUDE.local.md",
    ]


# Spec: the orchestrator's WT-L (31 Oct 2026): a retire refused trees for Lords' rendered copies
# (integrate-tooling-night, batch-8, c101-pin-reading); it now sets them aside in
# `<package>.scratch/lords-copies/`, which goes with the package. It is deletion tooling, so the
# dry run lists each copy and where it goes first, and moves nothing.
def test_retire_sets_lords_copies_aside_and_its_dry_run_lists_each(
    worktrees: ModuleType, shared: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tree = made(worktrees, shared)
    copies = lords_copies(tree, shared)

    worktrees.retire(shared, "pkg", act=False)
    said = capsys.readouterr().out
    assert str(tree.parent / "pkg.scratch" / "lords-copies") in said
    assert [path for path in copies if f"\n  {path}" not in said] == []
    assert [path for path in copies if not (tree / path).is_file()] == []

    worktrees.retire(shared, "pkg", act=True)
    retired = shared.parent / ".local" / "wt-retired"
    aside = retired / "pkg.scratch" / "lords-copies"
    assert (
        sorted(p.relative_to(aside).as_posix() for p in aside.rglob("*") if p.is_file()) == copies
    )
    assert not (retired / "pkg" / ".lords").exists()
    assert not (retired / "pkg" / "CLAUDE.local.md").exists()


def notes_beside_lords_block(tree: Path, shared: Path) -> None:
    lords_copies(tree, shared)
    (tree / "CLAUDE.local.md").write_text(LORDS_BLOCK + "my own notes\n", encoding="utf-8")


def a_skill_folder_lords_did_not_mark(tree: Path, shared: Path) -> None:
    lords_copies(tree, shared)
    (tree / ".claude/skills/spec-tests/.gitignore").write_text("# mine\n*\n", encoding="utf-8")


# Spec: WT-L: only what carries Lords' own marks is set aside. A person's notes beside Lords'
# block, or an ignored skill folder without Lords' `.gitignore`, still refuse the retire, and
# nothing moves.
@pytest.mark.parametrize("case", [notes_beside_lords_block, a_skill_folder_lords_did_not_mark])
def test_what_lords_did_not_render_still_refuses(
    worktrees: ModuleType, shared: Path, case: Callable[[Path, Path], None]
) -> None:
    tree = made(worktrees, shared)
    case(tree, shared)

    with pytest.raises(worktrees.Refused, match="ignored files outside build folders"):
        worktrees.retire(shared, "pkg", act=True)
    assert (tree / "CLAUDE.local.md").is_file()
    assert (tree / ".lords" / "role-coder.md").is_file()
    assert not (tree.parent / "pkg.scratch").exists()


# Spec: WT-L, from the orchestrator's note of 31 Oct 2026: PK-4+5's `frontend/node_modules` is a
# junction into permissions-page's tree, so retiring permissions-page would pull an install from
# under it. A link in another worktree that leads into the tree refuses its retire, by name.
def test_retire_refuses_while_another_worktree_links_into_it(
    worktrees: ModuleType, shared: Path
) -> None:
    tree = made(worktrees, shared)
    (tree / "node_modules").mkdir()
    borrower = made(worktrees, shared, "borrower")
    (borrower / "frontend").mkdir()
    link(tree / "node_modules", borrower / "frontend" / "node_modules")

    with pytest.raises(worktrees.Refused, match="links in other worktrees lead into it") as refused:
        worktrees.retire(shared, "pkg", act=True)
    assert str(borrower / "frontend" / "node_modules") in str(refused.value)
    assert (tree / "node_modules").is_dir()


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
