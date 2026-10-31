"""`just wt retire` (scripts/worktrees.py, WT-L): what a retire lets pass, each named, and what
it still refuses. Lords Command's own copies are set aside in the package's scratch, a commit the
owner file records as a proof passes the reflog guard, and a link from another worktree into the
tree refuses it. Every other guard: test_worktrees.py."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.setup.worktree_support import commit, git, link, made

if TYPE_CHECKING:
    from collections.abc import Callable
    from types import ModuleType

LORDS_BLOCK = "<!-- lords-command:begin -->\n@AGENTS.md\n<!-- lords-command:end -->\n"


def lords_copies(tree: Path, shared: Path) -> list[str]:
    """What Lords Command renders into a checkout, here and in the shared one: its role files and
    a stack skill's copy, each folder hidden by its own `.gitignore` of `*`, and the tree's
    instructions file, which the repository's `info/exclude` hides (lords-core sync.rs)."""
    common = Path(git(shared, "rev-parse", "--path-format=absolute", "--git-common-dir").strip())
    (common / "info").mkdir(exist_ok=True)
    with (common / "info" / "exclude").open("a", encoding="utf-8") as exclude:
        exclude.write("/CLAUDE.local.md\n/AGENTS.override.md\n")
    for checkout in (tree, shared):
        for folder, name in (
            (".lords", "role-coder.md"),
            (".claude/skills/spec-tests", "SKILL.md"),
        ):
            (checkout / folder).mkdir(parents=True, exist_ok=True)
            (checkout / folder / ".gitignore").write_bytes(b"*\n")
            (checkout / folder / name).write_text("fictional\n", encoding="utf-8")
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


def a_persons_file_in_lords_folder(tree: Path, shared: Path) -> None:
    lords_copies(tree, shared)
    (tree / ".lords" / "notes.md").write_text("my own notes\n", encoding="utf-8")


def an_edited_copy(tree: Path, shared: Path) -> None:
    lords_copies(tree, shared)
    (tree / ".claude/skills/spec-tests/SKILL.md").write_text("edited\n", encoding="utf-8")


# Spec: WT-L and Sol r1 on it: a file is set aside only as the copy Lords rendered, the same
# bytes as the shared checkout's, so nothing is lost when the purge removes it. A person's notes
# beside Lords' block, a person's file in Lords' folder, or an edited copy still refuse the
# retire, and nothing moves.
@pytest.mark.parametrize(
    "case", [notes_beside_lords_block, a_persons_file_in_lords_folder, an_edited_copy]
)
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


# Spec: Sol r1 on WT-L: setting copies aside moves each folder's marker last, so a move that
# stops part way leaves the rest ignored, and the same command finishes it; nothing is lost.
def test_a_set_aside_that_stops_part_way_is_finished_by_the_next_retire(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = made(worktrees, shared)
    copies = lords_copies(tree, shared)
    real_replace = Path.replace

    def stops_at_the_role_file(source: Path, target: Path) -> Path:
        if source.name == "role-coder.md":
            message = "a file held open"
            raise PermissionError(message)
        return real_replace(source, target)

    monkeypatch.setattr(Path, "replace", stops_at_the_role_file)
    with pytest.raises(worktrees.Refused, match="finishes it"):
        worktrees.retire(shared, "pkg", act=True)
    monkeypatch.setattr(Path, "replace", real_replace)

    worktrees.retire(shared, "pkg", act=True)
    aside = shared.parent / ".local" / "wt-retired" / "pkg.scratch" / "lords-copies"
    assert (
        sorted(p.relative_to(aside).as_posix() for p in aside.rglob("*") if p.is_file()) == copies
    )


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
