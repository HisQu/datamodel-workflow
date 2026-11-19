"""`just wt retire` (scripts/worktrees.py) has Lords Command take back its copies first
(`lords uninstall --place`, scripts/worktree_lords.py), while the tree is still in .local/wt, and
moves it only once Lords answers that no record of it remains. Any other answer, or none, refuses
the retire and moves nothing. Lords is a fake here (worktree_support.FakeLords); DMW's own
guards: test_worktrees.py."""

from __future__ import annotations

import importlib
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.setup.worktree_support import EXPIRES, FakeLords, expire, git, made

if TYPE_CHECKING:
    from collections.abc import Callable
    from types import ModuleType

LORDS = importlib.import_module("worktree_lords")


def lords_copy(tree: Path, shared: Path, name: str) -> None:
    """One of Lords' copies, which git ignores as Lords writes it: its role folder, ignored by
    its own .gitignore, or its instructions file, excluded by the repository."""
    if name == ".lords":
        (tree / name).mkdir()
        (tree / name / ".gitignore").write_bytes(b"*\n")
        (tree / name / "role-coder.md").write_text("fictional\n", encoding="utf-8")
        return
    common = Path(git(shared, "rev-parse", "--path-format=absolute", "--git-common-dir").strip())
    (common / "info").mkdir(exist_ok=True)
    (common / "info" / "exclude").write_text(f"/{name}\n", encoding="utf-8")
    (tree / name).write_text("<!-- lords-command:begin -->\n", encoding="utf-8")


def timed_out(command: list[str], **_options: object) -> subprocess.CompletedProcess[str]:
    raise subprocess.TimeoutExpired(command, LORDS.DEADLINE_SECONDS)


def older_lords(command: list[str], **_options: object) -> subprocess.CompletedProcess[str]:
    """A Lords without `--place`: its usage, no JSON."""
    return subprocess.CompletedProcess(command, 2, "lords: one home\n\nusage:\n", "")


# Spec: the orchestrator's brief (1 Nov 2026), its choice B on the size proposal (2 Nov) and Lords'
# Q10: while the tree is still at .local/wt/<pkg>, retire asks Lords' dry run, passes the guards
# with what Lords would take back set aside, runs `lords uninstall --repo v2 --place <tree>
# --apply --json`, and on exit 0 passes the guards again and moves the tree.
def test_retire_moves_the_tree_only_after_lords_took_back_its_copies(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = made(worktrees, shared)
    lords_copy(tree, shared, ".lords")
    lords = FakeLords(planned=((".lords", "remove"),))
    monkeypatch.setattr(LORDS, "capture", lords)

    worktrees.retire(shared, "pkg", act=True)

    asked = ["uninstall", "--repo", "v2", "--place", tree]
    assert lords.calls == [[*asked, "--json"], [*asked, "--apply", "--json"]]
    assert lords.tree_there == [True, True]
    assert not tree.exists()
    assert (shared.parent / ".local" / "wt-retired" / "pkg" / "notes.txt").is_file()


# Spec: the brief and Lords' Q2: exit 1 keeps a changed copy with its record, named, for a person
# to decide; exit 2 is a refusal, with its error; an answer that can't be read or none within the
# deadline refuses as well. The tree, its owner file and its branch stay.
@pytest.mark.parametrize(
    ("lords", "reason"),
    [
        (FakeLords(code=1, remaining=(".lords",)), r"a person decides(.|\n)*\.lords: changed"),
        (FakeLords(code=2, error="not a place of v2"), "not a place of v2"),
        (older_lords, "can't be read"),
        (timed_out, "didn't answer within"),
    ],
)
def test_retire_refuses_unless_lords_answers_that_no_record_remains(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    lords: Callable[[list[str]], subprocess.CompletedProcess[str]],
    reason: str,
) -> None:
    tree = made(worktrees, shared)
    monkeypatch.setattr(LORDS, "capture", lords)

    with pytest.raises(worktrees.Refused, match=reason):
        worktrees.retire(shared, "pkg", act=True)

    assert (tree / "notes.txt").is_file()
    assert (tree.parent / "pkg.owner.toml").is_file()
    assert not (shared.parent / ".local" / "wt-retired" / "pkg").exists()


# Spec: the brief: if Lords' binary is missing, a retire refuses rather than skip it.
def test_retire_refuses_when_lords_is_missing(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    tree = made(worktrees, shared)
    monkeypatch.setattr(LORDS, "capture", importlib.import_module("gate_runner.common").capture)
    monkeypatch.setattr(LORDS, "LORDS", tmp_path / "nowhere" / "lords.exe")

    with pytest.raises(worktrees.Refused, match="Lords can't run"):
        worktrees.retire(shared, "pkg", act=True)

    assert (tree / "notes.txt").is_file()


# Spec: BV-11 (a dry run lists what would move and changes nothing) and Lords' Q10 (the same
# command without --apply is its dry run): the guards set aside only what Lords would take back
# whole; an instructions file it would take only its block from stays, so they still name it.
@pytest.mark.parametrize(
    ("name", "action"), [(".lords", "remove"), ("CLAUDE.local.md", "remove-block")]
)
def test_a_dry_run_asks_lords_without_apply_and_sets_aside_what_it_would_take_back_whole(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch, name: str, action: str
) -> None:
    tree = made(worktrees, shared)
    lords_copy(tree, shared, name)
    lords = FakeLords(planned=((name, action),))
    monkeypatch.setattr(LORDS, "capture", lords)

    if action == "remove":
        worktrees.retire(shared, "pkg", act=False)
    else:
        with pytest.raises(worktrees.Refused, match=f"outside build folders:\\s+{name}"):
            worktrees.retire(shared, "pkg", act=False)

    assert lords.calls == [["uninstall", "--repo", "v2", "--place", tree, "--json"]]
    assert (tree / name).exists()


def draft_in_the_tree(tree: Path) -> None:
    (tree / "draft.txt").write_text("another agent's draft\n", encoding="utf-8")


def earlier_one_in_retired(tree: Path) -> None:
    """Where the tree's owner file would go, an earlier package's is left (Sol r1 S1)."""
    retired = tree.parent.parent / "wt-retired"
    retired.mkdir()
    (retired / "pkg.owner.toml").write_text('owner = "an earlier package"\n', encoding="utf-8")


# Spec: the orchestrator's choice B (2 Nov 2026): a refused retire changes nothing, above all the
# one `wt new` runs on its way through another agent's merged, expired tree (retire_expired):
# whether a guard keeps the tree or its things can't move where they go, Lords is asked only its
# dry run, and its copies stay.
@pytest.mark.parametrize("obstacle", [draft_in_the_tree, earlier_one_in_retired])
def test_a_refused_retire_leaves_lords_copies_also_on_its_way_through_another_tree(
    worktrees: ModuleType,
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    obstacle: Callable[[Path], None],
) -> None:
    tree = made(worktrees, shared)
    (tree.parent / "pkg.owner.toml").write_text('expires = "2026-10-01"\n', encoding="utf-8")
    lords_copy(tree, shared, ".lords")
    obstacle(tree)
    lords = FakeLords(planned=((".lords", "remove"),))
    monkeypatch.setattr(LORDS, "capture", lords)

    worktrees.retire_expired(shared)

    assert lords.calls == [["uninstall", "--repo", "v2", "--place", tree, "--json"]]
    assert (tree / ".lords" / "role-coder.md").is_file()
    assert (tree / "notes.txt").is_file()


# Spec: Lords' Q10 (its exit 0 is the ledger at that moment; DMW's guards, right before the move,
# check whatever is in the tree): a file written into it while Lords took its copies back keeps
# the tree, and the refusal says how to put Lords' copies back.
def test_what_comes_in_while_lords_takes_its_copies_back_keeps_the_tree(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = made(worktrees, shared)
    lords_copy(tree, shared, ".lords")
    lords = FakeLords(planned=((".lords", "remove"),), meanwhile="draft.txt")
    monkeypatch.setattr(LORDS, "capture", lords)

    with pytest.raises(worktrees.Refused, match=r"untracked(.|\n)*lords sync --repo v2 --place"):
        worktrees.retire(shared, "pkg", act=True)

    assert (tree / "draft.txt").is_file()
    assert not (shared.parent / ".local" / "wt-retired" / "pkg").exists()


def renew(tree: Path) -> None:
    renewal = f'owner = "a fictional builder"\nexpires = "{EXPIRES}"\n'
    (tree.parent / f"{tree.name}.owner.toml").write_text(renewal, encoding="utf-8")


# Spec: Sol's last fix check (P2, 19 Nov 2026), Johannes's decision: an automatic retire reads the
# owner file again right before Lords applies anything, so a package renewed while its guards ran
# keeps Lords' copies; Lords is asked only its dry run.
def test_a_package_renewed_during_the_guards_keeps_lords_copies(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = made(worktrees, shared)
    expire(shared, "pkg")
    lords_copy(tree, shared, ".lords")
    lords = FakeLords(planned=((".lords", "remove"),))
    monkeypatch.setattr(LORDS, "capture", lords)
    real = worktrees.retirement

    def renewed_meanwhile(*arguments: object, **options: object) -> object:
        renew(tree)
        return real(*arguments, **options)

    monkeypatch.setattr(worktrees, "retirement", renewed_meanwhile)

    with pytest.raises(worktrees.Refused, match="no longer expired"):
        worktrees.retire(shared, "pkg", act=True, automatic=True)

    assert (tree / ".lords" / "role-coder.md").is_file()
    assert lords.calls == [["uninstall", "--repo", "v2", "--place", tree, "--json"]]


# Spec: the same decision: a refusal once Lords took its copies back, a renewal among them, says
# how to put them back, as every other refusal after Lords acted does.
def test_a_package_renewed_while_lords_takes_back_names_how_to_restore_its_copies(
    worktrees: ModuleType, shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = made(worktrees, shared)
    expire(shared, "pkg")
    lords_copy(tree, shared, ".lords")
    lords = FakeLords(planned=((".lords", "remove"),))

    def renewed_while_applying(
        command: list[str], **options: object
    ) -> subprocess.CompletedProcess[str]:
        if "--apply" in command:
            renew(tree)
        return lords(command, **options)

    monkeypatch.setattr(LORDS, "capture", renewed_while_applying)

    with pytest.raises(worktrees.Refused, match=r"no longer expired(.|\n)*lords sync --repo v2"):
        worktrees.retire(shared, "pkg", act=True, automatic=True)

    assert (tree / "notes.txt").is_file()
    assert not (shared.parent / ".local" / "wt-retired" / "pkg").exists()
